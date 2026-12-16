
import uuid
from functools import lru_cache

from fastembed import TextEmbedding, SparseTextEmbedding
from qdrant_client import models
from pypdf import PdfReader
from docx import Document as DocxDocument

from app.services import vector_store


@lru_cache
def embedder():
    return TextEmbedding(
        model_name="sentence-transformers/all-MiniLM-L6-v2"
    )


@lru_cache
def sparse_embedder():
    return SparseTextEmbedding(
        model_name="Qdrant/bm25"
    )


def extract_pages(path: str, filename: str):
    ext = filename.lower().rsplit(".", 1)[-1]

    if ext == "pdf":
        reader = PdfReader(path)
        return [
            (i + 1, page.extract_text() or "")
            for i, page in enumerate(reader.pages)
        ]

    if ext == "docx":
        doc = DocxDocument(path)
        text = "\n".join(p.text for p in doc.paragraphs)
        return [(1, text)]

    if ext == "txt":
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            return [(1, f.read())]

    raise ValueError("Supported formats: PDF, DOCX and TXT")


def chunk_text(text: str, size: int = 1000, overlap: int = 150):
    text = " ".join(text.split())

    if not text:
        return []

    chunks = []
    start = 0

    while start < len(text):
        end = min(start + size, len(text))
        chunks.append(text[start:end])

        if end == len(text):
            break

        start = end - overlap

    return chunks


def ingest(
    path: str,
    filename: str,
    document_id: str,
    organization_id: str
):
    records = []

    for page, text in extract_pages(path, filename):
        for chunk in chunk_text(text):
            records.append({
                "text": chunk,
                "page": page
            })

    if not records:
        raise ValueError(
            "No extractable text found. Scanned PDFs need OCR."
        )

    texts = [record["text"] for record in records]

    # Generate dense embeddings
    dense_vectors = [
        vector.tolist()
        for vector in embedder().embed(texts)
    ]

    # Generate sparse embeddings
    sparse_vectors = list(
        sparse_embedder().embed(texts)
    )

    vector_store.ensure_collection(len(dense_vectors[0]))

    points = []

    for record, dense, sparse in zip(
        records, dense_vectors, sparse_vectors
    ):
        points.append(
            models.PointStruct(
                id=str(uuid.uuid4()),
                vector={
                    "dense": dense,
                    "sparse": models.SparseVector(
                        indices=sparse.indices.tolist(),
                        values=sparse.values.tolist()
                    )
                },
                payload={
                    "text": record["text"],
                    "page": record["page"],
                    "filename": filename,
                    "document_id": document_id,
                    "organization_id": organization_id
                }
            )
        )

    vector_store.upsert_chunks(points)

    return len(points)


def retrieve(
    question: str,
    organization_id: str,
    limit: int = 8
):
    # Generate dense query embedding
    dense_vector = next(
        embedder().query_embed(question)
    ).tolist()

    # Generate sparse query embedding
    sparse_vector = next(
        sparse_embedder().query_embed(question)
    )

    sparse_query = models.SparseVector(
        indices=sparse_vector.indices.tolist(),
        values=sparse_vector.values.tolist()
    )

    hits = vector_store.search_hybrid(
        dense_vector,
        sparse_query,
        organization_id,
        limit
    )

    return [
        {
            "text": hit.payload["text"],
            "filename": hit.payload["filename"],
            "page": hit.payload["page"],
            "score": float(hit.score)
        }
        for hit in hits
    ]
