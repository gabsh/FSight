import os
import re
from functools import lru_cache
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator
from slowapi import Limiter
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from qdrant_client.models import Filter, FieldCondition, MatchValue
from config import COLLECTION_NAME, COMPANIES, embed, qdrant, rerank, generate

def client_ip(request: Request) -> str:
    """Address of the visitor behind Traefik.

    Traefik adds the address it received the request from at the end of
    X-Forwarded-For. Reading the last entry ignores a header forged by the visitor.
    """
    hops = [h.strip() for h in request.headers.get("x-forwarded-for", "").split(",") if h.strip()]
    return hops[-1] if hops else get_remote_address(request)


limiter = Limiter(key_func=client_ip)
app = FastAPI()
app.state.limiter = limiter

app.add_middleware(SlowAPIMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://www.fsight.fr"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
    expose_headers=[],
)


@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    return JSONResponse(
        status_code=429,
        content={"detail": "Daily limit reached (100 queries/day). Come back tomorrow."},
    )


class SearchRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    ticker: str | None = None

    @field_validator("ticker")
    @classmethod
    def validate_ticker(cls, v):
        valid = set(COMPANIES.keys())
        if v is not None and v not in valid:
            raise ValueError(f"ticker must be one of {sorted(valid)}")
        return v


@lru_cache(maxsize=1)
def _fetch_dates():
    result = {}
    for ticker in COMPANIES:
        years = set()
        offset = None
        while True:
            points, offset = qdrant.scroll(
                collection_name=COLLECTION_NAME,
                scroll_filter=Filter(must=[FieldCondition(key="ticker", match=MatchValue(value=ticker))]),
                limit=1000,
                offset=offset,
                with_vectors=False,
                with_payload=["date"],
            )
            for p in points:
                years.add(int(p.payload["date"][:4]))
            if offset is None:
                break
        result[ticker] = sorted(years, reverse=True)
    return dict(result)


@app.get("/dates")
def get_dates():
    return _fetch_dates()


# Words that name a company in a question.
ALIASES = {
    "AAPL":  r"apple|aapl",
    "MSFT":  r"microsoft|msft|azure",
    "GOOGL": r"google|googl|alphabet",
    "AMZN":  r"amazon|amzn|aws",
    "META":  r"meta|facebook|instagram",
}
YEAR = re.compile(r"\b20[12]\d\b")


def mentioned_tickers(question: str) -> list[str]:
    return [t for t, names in ALIASES.items() if re.search(rf"\b(?:{names})\b", question, re.IGNORECASE)]


@lru_cache(maxsize=None)
def _latest_filing(ticker: str) -> str:
    latest, offset = "", None
    while True:
        points, offset = qdrant.scroll(
            collection_name=COLLECTION_NAME,
            scroll_filter=Filter(must=[FieldCondition(key="ticker", match=MatchValue(value=ticker))]),
            limit=1000,
            offset=offset,
            with_vectors=False,
            with_payload=["date"],
        )
        latest = max([latest] + [p.payload["date"] for p in points])
        if offset is None:
            return latest


def _candidates(vector: list[float], ticker: str | None, limit: int, date: str | None = None) -> list:
    must = [
        FieldCondition(key=key, match=MatchValue(value=value))
        for key, value in (("ticker", ticker), ("date", date))
        if value
    ]
    return qdrant.query_points(
        collection_name=COLLECTION_NAME,
        query=vector,
        query_filter=Filter(must=must) if must else None,
        limit=limit,
    ).points


def retrieve(question: str, ticker: str | None) -> list:
    """One search for one company. Otherwise each company gets its own excerpts."""
    vector = embed(question)
    named = [ticker] if ticker else mentioned_tickers(question)
    if len(named) == 1:
        candidates = _candidates(vector, named[0], 20)
        return rerank(question, candidates, top_n=6) if candidates else []

    tickers = named or list(COMPANIES)
    per_company = 3 if named else 2
    # Without a year in the question, companies are compared on their latest filing.
    any_year = bool(YEAR.search(question))
    candidates = [
        point
        for t in tickers
        for point in _candidates(vector, t, 10, None if any_year else _latest_filing(t))
    ]
    if not candidates:
        return []
    ranked = rerank(question, candidates, top_n=len(candidates))
    return [r for t in tickers for r in [c for c in ranked if c.payload["ticker"] == t][:per_company]]


@app.post("/search")
@limiter.limit("100/day")
def search(request: Request, req: SearchRequest):
    results = retrieve(req.question, req.ticker)
    if not results:
        raise HTTPException(status_code=404, detail="No results found")

    chunks = [
        {
            "ticker":  r.payload["ticker"],
            "date":    r.payload["date"],
            "text":    r.payload["text"],
            "section": r.payload.get("section", ""),
        }
        for r in results
    ]
    answer = generate(req.question, chunks)
    return {"answer": answer, "sources": chunks}


if os.path.isdir("dist"):
    app.mount("/", StaticFiles(directory="dist", html=True), name="static")
