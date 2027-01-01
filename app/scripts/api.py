import json
import os
import re
import textwrap
from functools import lru_cache
from fastapi import FastAPI, HTTPException, Request, Response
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


@app.get("/health")
def health():
    """Probe for Kubernetes: answers without calling Qdrant or a model."""
    return {"status": "ok"}


@app.get("/dates")
def get_dates(response: Response):
    response.headers["X-Passages"] = str(qdrant.count(collection_name=COLLECTION_NAME).count)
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


FIGURES_LINE = re.compile(r"\n[\s*`]*(?:json\s*)?FIGURES[\s*]*:(.*)\Z", re.DOTALL)
CITATION = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
SCALES = {"thousand": 1e3, "million": 1e6, "billion": 1e9, "trillion": 1e12}
SUFFIXES = {"k": 1e3, "m": 1e6, "b": 1e9, "t": 1e12}


def _matches(value: str, quote: str, text: str) -> bool:
    """True when the quote is in the excerpt and the displayed value says the same amount."""
    shown, quoted = NUMBER.search(value), NUMBER.search(quote)
    if not shown or not quoted or ("%" in value) != ("%" in quote):
        return False
    found = re.search(rf"(?<![\d.,]){re.escape(quote)}(?![\d]|[.,]\d)", text)
    if not found:
        return False

    x = float(shown.group().replace(",", ""))
    y = float(quoted.group().replace(",", ""))
    precision = 0.5 * 10 ** -len(shown.group().partition(".")[2])
    if "%" in value:
        return abs(x - y) <= precision

    suffix = re.match(r"\s*(k|m|b|t|thousand|million|billion|trillion)\b", value[shown.end():], re.IGNORECASE)
    unit = 1.0
    if suffix:
        word = suffix.group(1).lower()
        unit = SCALES.get(word) or SUFFIXES[word]

    # The scale written next to the number wins over the one announced for the table.
    after = quote[quoted.end():] + text[found.end():found.end() + 12]
    inline = re.match(r"\s*(thousand|million|billion|trillion)", after, re.IGNORECASE)
    if inline:
        scales = {SCALES[inline.group(1).lower()]}
    else:
        table = {SCALES[w.lower()] for w in re.findall(r"\bin (thousand|million|billion)s\b", text, re.IGNORECASE)}
        # A large "$" amount of a table in millions cannot be read as plain dollars.
        plain = not (table and unit == 1 and "$" in value and y >= 1000)
        scales = table | ({1.0} if plain else set())
    return any(abs(x * unit - y * scale) <= precision * unit * 1.000001 for scale in scales)


def compact(value: str) -> str:
    """Writes "$254,098 million" as "$254.1B" so that a figure fits on one line."""
    number = NUMBER.search(value)
    suffix = number and re.match(r"\s*(thousand|million|billion|trillion|[kmbt])\b", value[number.end():], re.IGNORECASE)
    if not suffix or "%" in value:
        return value
    word = suffix.group(1).lower()
    amount = float(number.group().replace(",", "")) * (SCALES.get(word) or SUFFIXES[word])
    for letter, scale in (("T", 1e12), ("B", 1e9), ("M", 1e6), ("K", 1e3)):
        if amount >= scale:
            short = f"{amount / scale:.{1 if amount / scale >= 100 else 2}f}".rstrip("0").rstrip(".")
            return f"{value[:number.start()]}{short}{letter}{value[number.end() + suffix.end():]}"
    return value


def _find_source(value: str, quote: str, source, cited: set, chunks: list[dict]):
    """The cited excerpt holding the figure, the one named by the model first."""
    # The model sometimes adds a "$" that the table only shows on its first row.
    quotes = [quote, quote.lstrip("$")]
    for n in sorted(cited, key=lambda n: (n != source, n)):
        if 1 <= n <= len(chunks):
            for q in quotes:
                if _matches(value, q, chunks[n - 1]["text"]):
                    return n, q
    return None


def split_figures(answer: str, chunks: list[dict]) -> tuple[str, list[dict]]:
    """Takes the FIGURES line off the answer and keeps only the figures found in a cited excerpt."""
    line = FIGURES_LINE.search("\n" + answer)
    if not line:
        return answer, []
    text = ("\n" + answer)[:line.start()].strip()
    try:
        raw = line.group(1)
        items = json.loads(raw[raw.index("["):raw.rindex("]") + 1])
    except ValueError:
        return text, []

    cited = {int(n) for group in CITATION.findall(text) for n in group.split(",")}
    figures = []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        value, label, source, quote = (item.get(k) for k in ("value", "label", "source", "quote"))
        if not all(isinstance(v, str) and v.strip() for v in (value, label, quote)):
            continue
        found = _find_source(value.strip(), quote.strip(), source, cited, chunks)
        if found:
            figures.append({"value": compact(value.strip())[:16], "label": textwrap.shorten(label, 60, placeholder="…"),
                            "source": found[0], "quote": found[1]})
    return text, figures[:3]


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
    answer, figures = split_figures(generate(req.question, chunks), chunks)
    return {"answer": answer, "sources": chunks, "figures": figures}


if os.path.isdir("dist"):
    app.mount("/", StaticFiles(directory="dist", html=True), name="static")
