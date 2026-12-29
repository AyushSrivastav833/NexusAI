from functools import lru_cache

from qdrant_client import QdrantClient, models

from app.core.config import settings


@lru_cache
def client():
    return QdrantClient(
        url=settings.qdrant_url,
        api_key=settings.qdrant_api_key or None,
        timeout=15
    )


def collection_exists() -> bool:
    return client().collection_exists(settings.qdrant_collection)


def ensure_payload_indexes(q):
    """Create filter indexes when a collection is created/updated, never per query."""
    collection = settings.qdrant_collection

    for field in ["organization_id", "document_id"]:
        q.create_payload_index(
            collection_name=collection,
            field_name=field,
            field_schema=models.PayloadSchemaType.KEYWORD,
            wait=True
        )


def ensure_collection(vector_size: int):
    q = client()
    collection = settings.qdrant_collection

    if q.collection_exists(collection):
        info = q.get_collection(collection)
        vectors = info.config.params.vectors

        if not isinstance(vectors, dict) or "dense" not in vectors:
            raise RuntimeError(
                f"Collection '{collection}' has an incompatible "
                "vector configuration. Create a new hybrid collection."
            )

        if (
            info.config.params.sparse_vectors is None
            or "sparse" not in info.config.params.sparse_vectors
        ):
            raise RuntimeError(
                f"Collection '{collection}' is missing its sparse vector. "
                "Create a new hybrid collection."
            )
    else:
        q.create_collection(
            collection_name=collection,
            vectors_config={
                "dense": models.VectorParams(
                    size=vector_size,
                    distance=models.Distance.COSINE
                )
            },
            sparse_vectors_config={
                "sparse": models.SparseVectorParams(
                    modifier=models.Modifier.IDF
                )
            }
        )

    ensure_payload_indexes(q)


def upsert_chunks(points):
    client().upsert(
        collection_name=settings.qdrant_collection,
        points=points,
        wait=True
    )


def search_hybrid(
    dense_vector,
    sparse_vector,
    organization_id: str,
    limit: int = 10
):
    q = client()
    collection = settings.qdrant_collection

    # A user may ask questions before uploading the first document.
    if not q.collection_exists(collection):
        return []

    query_filter = models.Filter(
        must=[
            models.FieldCondition(
                key="organization_id",
                match=models.MatchValue(value=organization_id)
            )
        ]
    )

    results = q.query_points(
        collection_name=collection,
        prefetch=[
            models.Prefetch(
                query=dense_vector,
                using="dense",
                filter=query_filter,
                limit=limit * 3
            ),
            models.Prefetch(
                query=sparse_vector,
                using="sparse",
                filter=query_filter,
                limit=limit * 3
            )
        ],
        query=models.FusionQuery(
            fusion=models.Fusion.RRF
        ),
        limit=limit,
        with_payload=True
    )

    return results.points


def delete_document(document_id: str, organization_id: str):
    if not collection_exists():
        return

    client().delete(
        collection_name=settings.qdrant_collection,
        points_selector=models.Filter(
            must=[
                models.FieldCondition(
                    key="document_id",
                    match=models.MatchValue(value=document_id)
                ),
                models.FieldCondition(
                    key="organization_id",
                    match=models.MatchValue(value=organization_id)
                )
            ]
        ),
        wait=True
    )
