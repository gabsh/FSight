import os
from openai import OpenAI
from qdrant_client import QdrantClient
import voyageai

QDRANT_HOST = os.getenv("QDRANT_HOST", "localhost")
QDRANT_PORT = int(os.getenv("QDRANT_PORT", 6333))

COLLECTION_NAME = "financial_docs_v2"
EMBEDDING_MODEL = "voyage-4-large"
EMBEDDING_DIM   = 1024

COMPANIES = {
    "AAPL":  "0000320193",
    "MSFT":  "0000789019",
    "GOOGL": "0001652044",
    "AMZN":  "0001018724",
    "META":  "0001326801",
}

HEADERS      = {"User-Agent": "FSight fs@gmail.com"}

_clientOpenAI = OpenAI()
qdrant = QdrantClient(host=QDRANT_HOST, port=QDRANT_PORT)

_clientVoyage = None

def _get_voyage():
    global _clientVoyage
    if _clientVoyage is None:
        _clientVoyage = voyageai.Client(api_key=os.getenv("VOYAGE_API_KEY"))
    return _clientVoyage


def embed(text: str) -> list[float]:
    return _get_voyage().embed([text], model=EMBEDDING_MODEL, input_type="query").embeddings[0]


def embed_documents(texts: list[str]) -> list[list[float]]:
    client = voyageai.Client(api_key=os.getenv("VOYAGE_API_KEY"), max_retries=8)
    return client.embed(texts, model=EMBEDDING_MODEL, input_type="document").embeddings


LLM_MODEL = "gpt-6-luna"

SYSTEM_PROMPT = """You are a financial analyst assistant specializing in SEC 10-K filings.
Answer in the language of the question, using only the numbered excerpts provided.

- Each excerpt starts with its number, company, filing date and section. A 10-K filed early in a year usually reports on the previous one, so take the period from the text, not only from the filing date.
- If the question asks for the latest figure or names no year, use the most recent period available and say which period it is.
- Table rows separate their cells with "|". Keep the units stated with the table.
- You may compare figures and do simple arithmetic on them. Do not use outside knowledge and do not speculate.
- If the excerpts answer only part of the question, answer that part and say what is missing. In a comparison, cover each company and name those without information.
- Only if nothing in the excerpts helps, say, in the language of the question: "I could not find this in the retrieved excerpts. Try naming a company or a year."
- Be concise. After each statement, cite the excerpts that support it by their numbers only, like [1] or [2][3].

If your answer states amounts or percentages, end with one extra line holding the most important ones (at most 3), as JSON:
FIGURES: [{"value": "$12.5B", "label": "Cloud revenue, fiscal 2024", "source": 1, "quote": "12,480"}]
"quote" is that number copied exactly as written in the excerpt "source". Do not list a number that you calculated yourself. Leave the line out if there is none."""


def _source(ticker: str, date: str, section: str) -> str:
    return f"{ticker}, filed {date}, {section}" if section else f"{ticker}, filed {date}"


def generate(question: str, chunks: list[dict]) -> str:
    # The numbers match the order of "sources" in the API response.
    context = "\n\n".join(
        f"[{i}] ({_source(c['ticker'], c['date'], c.get('section', ''))})\n{c['text']}"
        for i, c in enumerate(chunks, start=1)
    )
    response = _clientOpenAI.chat.completions.create(
        model=LLM_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user",   "content": f"Context:\n{context}\n\nQuestion: {question}"},
        ],
    )
    return response.choices[0].message.content


VOYAGE_RERANK_MODEL = "rerank-3"


def rerank(question: str, candidates: list, top_n: int) -> list:
    # The reranker needs the company and the year, absent from most chunks.
    docs = [
        f"{_source(p['ticker'], p['date'], p.get('section', ''))}\n{p['text']}"
        for p in (c.payload for c in candidates)
    ]
    result = _get_voyage().rerank(question, docs, model=VOYAGE_RERANK_MODEL, top_k=top_n)
    return [candidates[r.index] for r in result.results]
