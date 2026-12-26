import os
import uuid
import datetime
import requests
from qdrant_client.models import Distance, VectorParams, PointStruct, Filter, FieldCondition, MatchValue
from chunker import parse_and_chunk, context_header
from config import COLLECTION_NAME_V2, EMBEDDING_DIM_V2, HEADERS, COMPANIES, embed_documents, qdrant


# ─── Étape 1 : Téléchargement des docs ────────────────────────────────────────

def fetch_10k_filings(cik: str) -> list[tuple[str, str, bytes]]:
    cik_int  = str(int(cik))
    url      = f"https://data.sec.gov/submissions/CIK{cik}.json"
    response = requests.get(url, headers=HEADERS, timeout=30)

    if response.status_code != 200:
        print(f"Erreur EDGAR : {response.status_code}")
        exit(1)

    data = response.json()
    print(f"Société : {data['name']}")

    all_filings = {k: list(v) for k, v in data["filings"]["recent"].items()}
    for extra in data["filings"].get("files", []):
        url_extra  = f"https://data.sec.gov/submissions/{extra['name']}"
        extra_data = requests.get(url_extra, headers=HEADERS, timeout=30).json()
        for k, v in extra_data.items():
            if k in all_filings:
                all_filings[k].extend(v)

    forms             = all_filings["form"]
    accession_numbers = all_filings["accessionNumber"]
    primary_documents = all_filings["primaryDocument"]
    filing_dates      = all_filings["filingDate"]

    current_year = datetime.date.today().year
    ten_k_filings = [
        (accession_numbers[i], filing_dates[i], primary_documents[i])
        for i, form in enumerate(forms)
        if form == "10-K" and 2010 <= int(filing_dates[i][:4]) <= current_year
    ]
    print(f"  {len(ten_k_filings)} filings 10-K trouvés (2010–{current_year})")

    results = []
    os.makedirs("docs", exist_ok=True)

    for accession_number, date, primary_document in ten_k_filings:
        accession_clean = accession_number.replace("-", "")
        doc_url  = f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{accession_clean}/{primary_document}"
        filename = f"docs/{accession_number}.html"

        if os.path.exists(filename):
            print(f"  ⊘ Fichier déjà présent : {filename}")
            with open(filename, "rb") as f:
                results.append((accession_number, date, f.read()))
        else:
            doc_response = requests.get(doc_url, headers=HEADERS, timeout=60)
            if doc_response.status_code == 200:
                with open(filename, "wb") as f:
                    f.write(doc_response.content)
                print(f"  ✓ Téléchargé : {filename}")
                results.append((accession_number, date, doc_response.content))
            else:
                print(f"  ✗ Erreur {doc_response.status_code} pour {accession_number}")

    return results

# ─── Étape 3+4 : Embedding + Indexation dans Qdrant ──────────────────────────

def ensure_collection():
    existing = [c.name for c in qdrant.get_collections().collections]
    if COLLECTION_NAME_V2 not in existing:
        qdrant.create_collection(
            collection_name=COLLECTION_NAME_V2,
            vectors_config=VectorParams(size=EMBEDDING_DIM_V2, distance=Distance.COSINE)
        )
        print(f"  Collection '{COLLECTION_NAME_V2}' créée")
    else:
        print(f"  Collection '{COLLECTION_NAME_V2}' déjà existante")


def delete_existing(accession_number: str):
    qdrant.delete(
        collection_name=COLLECTION_NAME_V2,
        points_selector=Filter(
            must=[FieldCondition(
                key="accession_number",
                match=MatchValue(value=accession_number)
            )]
        )
    )


# voyage-4-large accepts 1,000 texts and 120K tokens per request. 200K characters
# of English stay well below the token limit.
EMBED_BATCH_SIZE  = 128
EMBED_BATCH_CHARS = 200_000


def batches(texts: list[str]):
    batch, size = [], 0
    for text in texts:
        if batch and (len(batch) == EMBED_BATCH_SIZE or size + len(text) > EMBED_BATCH_CHARS):
            yield batch
            batch, size = [], 0
        batch.append(text)
        size += len(text)
    if batch:
        yield batch


def index_chunks(chunks: list[dict], accession_number: str, date: str, ticker: str):
    texts = [f"{context_header(ticker, date, c['section'])}\n{c['text']}" for c in chunks]
    vectors = [v for batch in batches(texts) for v in embed_documents(batch)]
    points = [
        PointStruct(
            id=str(uuid.uuid4()),
            vector=vector,
            payload={
                "ticker":           ticker,
                "accession_number": accession_number,
                "date":             date,
                "doc_type":         "10-K",
                "chunk_index":      i,
                "section":          chunk["section"],
                "text":             chunk["text"],
            }
        )
        for i, (chunk, vector) in enumerate(zip(chunks, vectors))
    ]
    for i in range(0, len(points), 256):
        qdrant.upsert(collection_name=COLLECTION_NAME_V2, points=points[i:i + 256])

    print(f"  ✓ {len(points)} chunks indexés dans Qdrant")

# ─── Pipeline principal ───────────────────────────────────────────────────────

def main():
    print("\n=== FSight — Pipeline d'ingestion ===\n")

    ensure_collection()

    for ticker, cik in COMPANIES.items():
        print(f"\n► Entreprise : {ticker} (CIK {cik})")
        filings = fetch_10k_filings(cik)

        for accession_number, date, html_content in filings:
            print(f"\n  Filing {accession_number} ({date})")
            chunks = parse_and_chunk(html_content)
            print(f"  {len(chunks)} chunks générés")
            delete_existing(accession_number)
            index_chunks(chunks, accession_number, date, ticker)

    print("\n=== Pipeline terminé ===")


if __name__ == "__main__":
    main()
