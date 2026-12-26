import os
from openai import OpenAI
from qdrant_client import QdrantClient
import voyageai

QDRANT_HOST = os.getenv("QDRANT_HOST", "localhost")
QDRANT_PORT = int(os.getenv("QDRANT_PORT", 6333))

COLLECTION_NAME = "financial_docs"
EMBEDDING_MODEL = "text-embedding-3-small"
EMBEDDING_DIM   = 1536

# Second index, filled by ingestor.py while the API still reads the first one.
COLLECTION_NAME_V2     = "financial_docs_v2"
VOYAGE_EMBEDDING_MODEL = "voyage-4-large"
EMBEDDING_DIM_V2       = 1024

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
    return _clientOpenAI.embeddings.create(model=EMBEDDING_MODEL, input=text).data[0].embedding


def embed_documents(texts: list[str]) -> list[list[float]]:
    client = voyageai.Client(api_key=os.getenv("VOYAGE_API_KEY"), max_retries=8)
    return client.embed(texts, model=VOYAGE_EMBEDDING_MODEL, input_type="document").embeddings


LLM_MODEL = "gpt-6-luna"

SYSTEM_PROMPT = (
    "You are a financial analyst assistant specializing in SEC 10-K filings. "
    "Always respond in the same language as the user's question. "
    "Answer the user's question using ONLY the information present in the provided excerpts."
    "If the excerpts do not contain enough information to answer the question, "
    "answer in the language of the question by translating : 'I could not find any relevant information in the available documents. Please check if the company symbol matches the one you provide in your query or try another question.' "
    "Do NOT infer, speculate, or use any knowledge outside of the provided excerpts. "
    "Be concise and factual. Each excerpt starts with its number in square brackets. "
    "After each statement, cite the excerpts that support it by their numbers only, like [1] or [2][3]."
)


def generate(question: str, chunks: list[dict]) -> str:
    # The numbers match the order of "sources" in the API response.
    context = "\n\n".join(
        f"[{i}] ({c['ticker']}, filed {c['date']})\n{c['text']}"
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
    docs = [c.payload["text"] for c in candidates]
    result = _get_voyage().rerank(question, docs, model=VOYAGE_RERANK_MODEL, top_k=top_n)
    return [candidates[r.index] for r in result.results]
