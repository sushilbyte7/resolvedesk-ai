"""Qdrant vector store for knowledge-base articles and resolved tickets.

Two modes, same code:
- Server mode when QDRANT_URL is set (docker-compose runs qdrant:6333).
- Local embedded mode (path-based) when it is not, so the app genuinely
  runs with no Docker and no extra service.

Collections: `kb_articles` and `resolved_tickets`, cosine distance,
payload carries kind/id/title/category/body so search results need no
extra database round-trip.
"""
import threading

from django.conf import settings

from . import embeddings
from .models import KnowledgeArticle, Ticket

KB_COLLECTION = "kb_articles"
TICKET_COLLECTION = "resolved_tickets"
VECTOR_SIZE = 384  # all-MiniLM-L6-v2

_lock = threading.Lock()
_client = None
_client_key = None


def get_client():
    global _client, _client_key
    key = (settings.QDRANT_URL, str(settings.QDRANT_PATH))
    if _client is not None and _client_key == key:
        return _client
    with _lock:
        if _client is None or _client_key != key:
            from qdrant_client import QdrantClient

            if settings.QDRANT_URL:
                _client = QdrantClient(url=settings.QDRANT_URL, timeout=10)
            else:
                _client = QdrantClient(path=str(settings.QDRANT_PATH))
            _client_key = key
    return _client


def reset_client():
    """For tests that point QDRANT_PATH somewhere temporary."""
    global _client, _client_key
    with _lock:
        if _client is not None:
            try:
                _client.close()
            except Exception:
                pass
        _client = None
        _client_key = None


def ensure_collections(client=None):
    from qdrant_client.models import Distance, VectorParams

    client = client or get_client()
    existing = {c.name for c in client.get_collections().collections}
    for name in (KB_COLLECTION, TICKET_COLLECTION):
        if name not in existing:
            client.create_collection(
                collection_name=name,
                vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE),
            )
    return client


def _article_point(article):
    from qdrant_client.models import PointStruct

    return PointStruct(
        id=article.id,
        vector=embeddings.embed_one(f"{article.title}. {article.body}"),
        payload={"kind": "article", "id": article.id, "title": article.title,
                 "category": article.category, "body": article.body},
    )


def _ticket_text(ticket):
    agent_reply = next((m.body for m in ticket.messages.all() if m.kind == "agent"), "")
    return f"{ticket.subject}. {ticket.body} {agent_reply}", agent_reply


def _ticket_point(ticket):
    from qdrant_client.models import PointStruct

    text, agent_reply = _ticket_text(ticket)
    return PointStruct(
        id=ticket.id,
        vector=embeddings.embed_one(text),
        payload={"kind": "ticket", "id": ticket.id, "title": ticket.subject,
                 "category": ticket.category, "body": agent_reply or ticket.body,
                 "resolution_hours": ticket.resolution_hours},
    )


def index_article(article):
    client = ensure_collections()
    client.upsert(collection_name=KB_COLLECTION, points=[_article_point(article)])


def index_ticket(ticket):
    """Index a resolved ticket; remove it from the index if not resolved."""
    client = ensure_collections()
    if ticket.status != "resolved":
        client.delete(collection_name=TICKET_COLLECTION, points_selector=[ticket.id])
        return False
    client.upsert(collection_name=TICKET_COLLECTION, points=[_ticket_point(ticket)])
    return True


def index_all(recreate=False) -> dict:
    """Embed every KB article and resolved ticket into Qdrant."""
    client = get_client()
    if recreate:
        for name in (KB_COLLECTION, TICKET_COLLECTION):
            if client.collection_exists(name):
                client.delete_collection(name)
    ensure_collections(client)

    articles = list(KnowledgeArticle.objects.all())
    if articles:
        texts = [f"{a.title}. {a.body}" for a in articles]
        vectors = embeddings.embed(texts)
        from qdrant_client.models import PointStruct

        client.upsert(collection_name=KB_COLLECTION, points=[
            PointStruct(id=a.id, vector=v, payload={
                "kind": "article", "id": a.id, "title": a.title,
                "category": a.category, "body": a.body})
            for a, v in zip(articles, vectors)])

    tickets = list(Ticket.objects.filter(status="resolved").prefetch_related("messages"))
    if tickets:
        texts, replies = [], []
        for t in tickets:
            text, reply = _ticket_text(t)
            texts.append(text)
            replies.append(reply)
        vectors = embeddings.embed(texts)
        from qdrant_client.models import PointStruct

        client.upsert(collection_name=TICKET_COLLECTION, points=[
            PointStruct(id=t.id, vector=v, payload={
                "kind": "ticket", "id": t.id, "title": t.subject,
                "category": t.category, "body": reply or t.body,
                "resolution_hours": t.resolution_hours})
            for t, v, reply in zip(tickets, vectors, replies)])

    if articles:
        from django.utils import timezone
        KnowledgeArticle.objects.filter(
            id__in=[a.id for a in articles]).update(indexed_at=timezone.now())
    return counts(client)


def counts(client=None) -> dict:
    client = client or get_client()
    ensure_collections(client)
    return {
        KB_COLLECTION: client.count(KB_COLLECTION).count,
        TICKET_COLLECTION: client.count(TICKET_COLLECTION).count,
    }


def search(query: str, top_k: int = 4, exclude_ticket_id=None) -> list[dict]:
    """Semantic search across both collections, merged by cosine score.

    Lazily indexes on first use if the collections are empty but the
    database has content, so a fresh checkout works without a manual step.
    """
    client = ensure_collections()
    current = counts(client)
    if current[KB_COLLECTION] == 0 and KnowledgeArticle.objects.exists():
        index_all()
    vector = embeddings.embed_one(query)
    hits = []
    for name in (KB_COLLECTION, TICKET_COLLECTION):
        result = client.query_points(
            collection_name=name, query=vector, limit=top_k + 3, with_payload=True)
        for point in result.points:
            payload = dict(point.payload or {})
            if exclude_ticket_id and payload.get("kind") == "ticket" \
                    and payload.get("id") == exclude_ticket_id:
                continue
            hits.append({**payload, "score": round(float(point.score), 3)})
    hits.sort(key=lambda h: h["score"], reverse=True)
    return [h for h in hits[:top_k] if h["score"] > 0.2]


def delete_article(article_id):
    """Remove one article from the index (KB editor delete)."""
    client = ensure_collections()
    client.delete(collection_name=KB_COLLECTION, points_selector=[article_id])
