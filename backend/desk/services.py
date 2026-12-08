"""The brains of ResolveDesk.

Retrieval is semantic: sentence embeddings (all-MiniLM-L6-v2 via fastembed)
searched in Qdrant — server mode under Docker, local embedded mode
otherwise. TF-IDF from Phase 1 stays as an automatic fallback if the
embedding model or Qdrant is unavailable, and every result says which
retriever answered so the UI never overclaims.

The classifier is TF-IDF + Logistic Regression trained on the seeded
tickets plus a set of hand-written examples below. Small data, so the API
always returns a confidence and the UI labels predictions as predictions.
"""
import json
import re
import urllib.request

from django.conf import settings
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.pipeline import make_pipeline

from .models import CustomerAsk, KnowledgeArticle, Ticket

# ---------------------------------------------------------------- classifier

# Hand-written training examples: (text, category, priority).
# These exist because 24 seed tickets alone are too few to train on.
EXTRA_EXAMPLES = [
    ("refund not received money back bank account", "billing", "high"),
    ("charged twice double payment deducted", "billing", "urgent"),
    ("invoice gst tax bill download", "billing", "low"),
    ("payment failed but amount deducted upi", "billing", "urgent"),
    ("coupon code not applying discount price", "billing", "medium"),
    ("emi option not showing at payment", "billing", "low"),
    ("price dropped after order price difference", "billing", "medium"),
    ("refund to wallet instead of bank", "billing", "medium"),
    ("app crashes closes checkout pay button", "bug", "high"),
    ("website page not loading blank screen error", "bug", "high"),
    ("login otp not coming cannot sign in", "bug", "high"),
    ("images not loading product page broken", "bug", "medium"),
    ("search results wrong showing unrelated items", "bug", "low"),
    ("cart items disappear after refresh", "bug", "medium"),
    ("app freezing hanging slow android update", "bug", "medium"),
    ("notification bell showing wrong count", "bug", "low"),
    ("order not delivered late delivery date passed", "orders", "high"),
    ("change delivery address wrong address order", "orders", "medium"),
    ("track my order where is my package shipment", "orders", "medium"),
    ("cancel my order before dispatch", "orders", "medium"),
    ("wrong item delivered different product received", "orders", "high"),
    ("damaged product received broken packaging", "orders", "high"),
    ("delivery boy did not come marked delivered", "orders", "urgent"),
    ("partial order received missing items parcel", "orders", "high"),
    ("exchange size medium to large kurta", "returns", "medium"),
    ("return pickup not scheduled reverse pickup", "returns", "medium"),
    ("want to return shoes does not fit", "returns", "low"),
    ("exchange colour different shade received", "returns", "low"),
    ("return window expired can i still return", "returns", "medium"),
    ("pickup agent refused damaged tag missing", "returns", "high"),
    ("exchange product out of stock alternative", "returns", "medium"),
    ("returned item refund pending pickup done", "returns", "high"),
    ("change email address account settings", "account", "low"),
    ("forgot password reset link not working", "account", "medium"),
    ("delete my account personal data", "account", "medium"),
    ("update phone number mobile number change", "account", "low"),
    ("account locked too many login attempts", "account", "high"),
    ("wishlist items missing saved products gone", "account", "low"),
    ("profile name spelling correction", "account", "low"),
    ("two accounts merge duplicate account", "account", "medium"),
]


# Phase 3: 120 more hand-written examples in the way customers actually
# type (short, Hinglish-tinged), so the classifier sees real phrasing.
EXTRA_EXAMPLES += [
    # billing
    ("paisa kat gaya lekin order confirm nahi hua", "billing", "urgent"),
    ("refund kab aayega kitne din lagega", "billing", "medium"),
    ("card se payment hua bank me refund nahi dikha", "billing", "high"),
    ("galti se do baar payment ho gaya ek wapas karo", "billing", "urgent"),
    ("cod order tha delivery par zyada paisa liya", "billing", "medium"),
    ("wallet balance use nahi ho raha checkout par", "billing", "low"),
    ("gift card balance zero dikha raha hai", "billing", "medium"),
    ("gst invoice chahiye company ke naam par", "billing", "low"),
    ("bill me tax zyada laga hai samjhao", "billing", "medium"),
    ("offer me cashback nahi mila bank account me", "billing", "medium"),
    ("price badh gaya cart me daalne ke baad", "billing", "low"),
    ("emi par interest free nahi dikha raha", "billing", "low"),
    ("upi payment pending dikha raha paisa kata hai", "billing", "urgent"),
    ("refund amount kam aaya pura paisa nahi mila", "billing", "high"),
    ("subscription auto renew ho gaya cancel karo paisa wapas", "billing", "high"),
    ("delivery charge free bola tha phir bhi laga", "billing", "medium"),
    ("coupon apply kiya phir bhi total same hai", "billing", "medium"),
    ("bank statement me unknown charge dikha", "billing", "high"),
    ("partial refund mila baki kab milega", "billing", "medium"),
    ("invoice download nahi ho raha pdf error", "billing", "low"),
    ("payment success but order failed money stuck", "billing", "urgent"),
    ("charged for cancelled order refund please", "billing", "high"),
    ("discount not applied on sale price", "billing", "low"),
    ("refund to source account or wallet confirm", "billing", "low"),
    # bug
    ("app khulte hi band ho jata hai", "bug", "high"),
    ("payment button dabate hi screen freeze", "bug", "high"),
    ("otp aata hai lekin verify nahi hota", "bug", "high"),
    ("photo upload karte hi error aa jata", "bug", "medium"),
    ("address save nahi ho raha baar baar mangta hai", "bug", "medium"),
    ("filter lagate hi results gayab ho jate", "bug", "low"),
    ("video play nahi ho raha product page par", "bug", "low"),
    ("dark mode me text dikhai nahi deta", "bug", "low"),
    ("checkout page par pincode galat bol raha", "bug", "high"),
    ("wishlist me add karne par login mangta hai baar baar", "bug", "medium"),
    ("app update ke baad orders nahi dikh rahe", "bug", "high"),
    ("search me hindi likhne par kuch nahi milta", "bug", "low"),
    ("cart total galat calculate ho raha hai", "bug", "high"),
    ("back button dabane par app home chala jata", "bug", "low"),
    ("notification aata hai lekin order status same", "bug", "medium"),
    ("size chart khul nahi raha mobile par", "bug", "low"),
    ("login ke baad bhi guest dikha raha hai", "bug", "medium"),
    ("page refresh karne par form khali ho jata", "bug", "medium"),
    ("ios app crashes on opening camera", "bug", "high"),
    ("website shows 500 error on checkout", "bug", "urgent"),
    ("button not clickable on product page", "bug", "medium"),
    ("app very slow loading takes one minute", "bug", "medium"),
    ("wrong language showing in app settings", "bug", "low"),
    ("map location pin not moving address select", "bug", "medium"),
    # orders
    ("order kal aana tha abhi tak nahi aaya", "orders", "high"),
    ("parcel delivered dikha raha ghar par kuch nahi aaya", "orders", "urgent"),
    ("galat address par bhej diya order", "orders", "high"),
    ("order cancel karna hai dispatch se pehle", "orders", "medium"),
    ("do item order kiye ek hi aaya dusra missing", "orders", "high"),
    ("box khula hua mila seal tooti thi", "orders", "high"),
    ("delivery wala phone nahi utha raha", "orders", "medium"),
    ("tracking id se kuch pata nahi chal raha", "orders", "medium"),
    ("order ka status teen din se same hai", "orders", "medium"),
    ("prepaid order hai phir bhi cod mang raha delivery par", "orders", "high"),
    ("galat size bhej diya order me", "orders", "medium"),
    ("product toota hua mila packing me hi", "orders", "high"),
    ("delivery date aage badhani hai ghar par nahi honge", "orders", "low"),
    ("order confirm message nahi aaya email par", "orders", "medium"),
    ("same order do baar place ho gaya ek cancel karo", "orders", "high"),
    ("courier wala dusre sheher le gaya parcel", "orders", "high"),
    ("order delivered to neighbour without informing", "orders", "medium"),
    ("package left at gate got stolen", "orders", "urgent"),
    ("change phone number for delivery agent", "orders", "medium"),
    ("order stuck at warehouse for five days", "orders", "high"),
    ("received empty box nothing inside", "orders", "urgent"),
    ("delivery attempted but nobody called me", "orders", "medium"),
    ("want invoice copy inside parcel missing", "orders", "low"),
    ("order quantity wrong sent one instead of three", "orders", "high"),
    # returns
    ("size chhota hai bada size chahiye exchange", "returns", "medium"),
    ("return pickup wala aaya nahi teen din ho gaye", "returns", "high"),
    ("colour pasand nahi aaya dusra colour chahiye", "returns", "low"),
    ("product use nahi kiya return karna hai", "returns", "low"),
    ("exchange me jo size chahiye wo stock me nahi", "returns", "medium"),
    ("pickup ke time ghar par nahi tha dobara bhejo", "returns", "medium"),
    ("return reject kar diya wajah samajh nahi aayi", "returns", "high"),
    ("tag nikal gaya tha return hoga kya", "returns", "medium"),
    ("gift mila tha return kar sakte hain kya", "returns", "low"),
    ("exchange product bhi kharab nikla", "returns", "high"),
    ("return window kal khatam ho raha jaldi pickup karo", "returns", "high"),
    ("do product return karne hain ek hi pickup hua", "returns", "medium"),
    ("quality achhi nahi lagi paisa wapas chahiye", "returns", "medium"),
    ("wrong product return pickup schedule karo", "returns", "medium"),
    ("exchange ke badle refund le sakte hain", "returns", "low"),
    ("pickup agent ne package lene se mana kiya", "returns", "high"),
    ("return label print nahi ho raha", "returns", "low"),
    ("shoes tight hain ek size bada bhejo", "returns", "medium"),
    ("returned item quality check fail bol rahe", "returns", "high"),
    ("exchange delivery late ho rahi hai", "returns", "medium"),
    ("want to return because ordered by mistake", "returns", "low"),
    ("return pickup address change karna hai", "returns", "medium"),
    ("damaged item return without original box", "returns", "medium"),
    ("refund after return pickup completed waiting", "returns", "high"),
    # account
    ("password bhool gaya reset link nahi aa raha", "account", "medium"),
    ("email change karna hai purana band ho gaya", "account", "medium"),
    ("account delete karna hai data hata do", "account", "medium"),
    ("mobile number update karna hai profile me", "account", "low"),
    ("dusra account ban gaya purana wala chahiye", "account", "medium"),
    ("naam ki spelling galat hai profile me theek karo", "account", "low"),
    ("address book me purana address delete nahi hota", "account", "low"),
    ("login history me unknown device dikha", "account", "high"),
    ("account hack ho gaya lagta hai password badlo", "account", "urgent"),
    ("wishlist khali dikha rahi saare item gayab", "account", "medium"),
    ("notification band karne hain settings kahan hai", "account", "low"),
    ("profile photo upload nahi ho rahi", "account", "low"),
    ("date of birth galat dal gayi change karo", "account", "low"),
    ("saved card delete karna hai account se", "account", "medium"),
    ("two factor authentication on karna hai", "account", "low"),
    ("account verify karne ke liye document manga hai", "account", "medium"),
    ("guest order ko account se link karna hai", "account", "low"),
    ("email par spam bahut aa raha unsubscribe karo", "account", "low"),
    ("account suspended dikha raha wajah batao", "account", "high"),
    ("change account name after marriage", "account", "low"),
    ("cannot update profile address pincode error", "account", "medium"),
    ("delete saved addresses from account", "account", "low"),
    ("merge loyalty points from old account", "account", "medium"),
    ("account locked after wrong password attempts", "account", "high"),
]

_classifier_cache = {}


def _classifier_pipeline():
    """Word n-grams catch phrases ("refund not received"); character
    n-grams catch the way customers actually type — typos, Hinglish
    spellings, glued words. Phase 3 measured both together against
    word-only on a held-out split and kept the union."""
    from sklearn.pipeline import FeatureUnion

    features = FeatureUnion([
        ("word", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)),
        ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5),
                                 sublinear_tf=True)),
    ])
    return make_pipeline(
        features, LogisticRegression(max_iter=1000, C=4, class_weight="balanced"))


def _train_classifier():
    texts, cats, pris = [], [], []
    for t in Ticket.objects.all():
        texts.append(f"{t.subject} {t.body}")
        cats.append(t.category)
        pris.append(t.priority)
    for text, cat, pri in EXTRA_EXAMPLES:
        texts.append(text)
        cats.append(cat)
        pris.append(pri)
    cat_model = _classifier_pipeline()
    pri_model = _classifier_pipeline()
    cat_model.fit(texts, cats)
    pri_model.fit(texts, pris)
    return cat_model, pri_model


def classify(subject: str, body: str) -> dict:
    """Predict category + priority for a new ticket, with confidence."""
    key = Ticket.objects.count()
    if _classifier_cache.get("key") != key:
        _classifier_cache["models"] = _train_classifier()
        _classifier_cache["key"] = key
    cat_model, pri_model = _classifier_cache["models"]
    text = [f"{subject} {body}"]
    cat = cat_model.predict(text)[0]
    pri = pri_model.predict(text)[0]
    confidence = float(min(cat_model.predict_proba(text).max(),
                           pri_model.predict_proba(text).max()))
    return {"category": cat, "priority": pri, "confidence": round(confidence, 3)}


# ----------------------------------------------------------------- retrieval

class TfidfRetriever:
    """Keyword fallback. Same interface as the embedding retriever."""

    name = "tfidf-fallback"

    def _corpus(self, exclude_ticket_id=None):
        docs = []
        for a in KnowledgeArticle.objects.all():
            docs.append({"kind": "article", "id": a.id, "title": a.title,
                         "text": f"{a.title}. {a.body}", "body": a.body})
        resolved = Ticket.objects.filter(status="resolved").prefetch_related("messages")
        for t in resolved:
            if exclude_ticket_id and t.id == exclude_ticket_id:
                continue
            agent_reply = next((m.body for m in t.messages.all() if m.kind == "agent"), "")
            docs.append({"kind": "ticket", "id": t.id, "title": t.subject,
                         "text": f"{t.subject}. {t.body} {agent_reply}",
                         "body": agent_reply or t.body,
                         "resolution_hours": t.resolution_hours})
        return docs

    def search(self, query: str, top_k: int = 4, exclude_ticket_id=None) -> list[dict]:
        docs = self._corpus(exclude_ticket_id)
        if not docs:
            return []
        vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
        matrix = vectorizer.fit_transform([d["text"] for d in docs] + [query])
        scores = cosine_similarity(matrix[-1], matrix[:-1])[0]
        ranked = sorted(zip(docs, scores), key=lambda pair: pair[1], reverse=True)
        return [{**doc, "score": round(float(score), 3)}
                for doc, score in ranked[:top_k] if score > 0.03]


class EmbeddingRetriever:
    """Semantic search: embeddings in Qdrant (see desk/vectorstore.py)."""

    name = "embeddings+qdrant"

    def search(self, query: str, top_k: int = 4, exclude_ticket_id=None) -> list[dict]:
        from . import vectorstore

        return vectorstore.search(query, top_k=top_k,
                                  exclude_ticket_id=exclude_ticket_id)


def get_retriever():
    return EmbeddingRetriever()


def search_with_fallback(query: str, top_k: int = 4, exclude_ticket_id=None):
    """Returns (hits, retriever_name). Falls back to TF-IDF on any failure
    in the embedding/Qdrant path, and says so."""
    try:
        hits = EmbeddingRetriever().search(
            query, top_k=top_k, exclude_ticket_id=exclude_ticket_id)
        return hits, EmbeddingRetriever.name
    except Exception:
        import logging
        logging.getLogger(__name__).exception(
            "Embedding retrieval failed; falling back to TF-IDF")
        hits = TfidfRetriever().search(
            query, top_k=top_k, exclude_ticket_id=exclude_ticket_id)
        return hits, TfidfRetriever.name


def similar_tickets(ticket: Ticket, top_k: int = 3):
    hits, retriever = search_with_fallback(
        f"{ticket.subject} {ticket.body}",
        top_k=top_k + 3, exclude_ticket_id=ticket.id)
    return [h for h in hits if h["kind"] == "ticket"][:top_k], retriever


# ---------------------------------------------------------------- suggestion

def _first_sentences(text: str, limit: int = 2) -> str:
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return " ".join(parts[:limit]).strip()


def _gemini_reply(ticket, hits) -> str | None:
    """Optional: only when GEMINI_API_KEY is set in the environment."""
    if not settings.GEMINI_API_KEY:
        return None
    context = "\n\n".join(f"[{h['kind']}: {h['title']}] {h['body'][:600]}" for h in hits)
    prompt = (
        "You write customer support replies for an Indian e-commerce store. "
        "Reply to the customer using only the context below. Be specific, polite, "
        "under 120 words. Do not invent order details.\n\n"
        f"Customer ticket: {ticket.subject}\n{ticket.body}\n\nContext:\n{context}")
    payload = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode()
    req = urllib.request.Request(
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.5-flash:generateContent?key={settings.GEMINI_API_KEY}",
        data=payload, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read())
        return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception:
        return None  # fall back to extractive composition


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [p.strip() for p in parts if len(p.strip()) > 15]


def _best_sentences(query: str, texts: list[str], limit: int = 2,
                    min_score: float = 0.25) -> list[str]:
    """Pick the sentences closest in meaning to the customer's question.

    Phase 2 took the first sentences of the best article, which are
    usually the generic intro — correct, but the answer-relevancy score
    (50%) showed drafts wandered. Selecting by embedding similarity to
    the question keeps only the sentences that answer it. Sentences stay
    verbatim from the sources, so faithfulness holds.
    """
    candidates = []
    for text in texts:
        candidates.extend(_sentences(text))
    if not candidates:
        return []
    try:
        from . import embeddings

        query_vec = embeddings.embed_one(query)
        vectors = embeddings.embed(candidates)
        scored = sorted(
            ((embeddings.cosine(query_vec, v), s)
             for v, s in zip(vectors, candidates)),
            key=lambda pair: pair[0], reverse=True)
        picked, seen = [], set()
        for score, sentence in scored:
            if score < min_score or sentence in seen:
                continue
            picked.append(sentence)
            seen.add(sentence)
            if len(picked) >= limit:
                break
        if picked:
            return picked
    except Exception:
        pass  # embeddings unavailable: fall back to leading sentences
    return candidates[:limit]


def compose_answer(hits, query: str = "") -> str:
    """The grounded part of a draft: the most relevant sentences from the
    best KB article, plus what fixed a similar ticket when that is
    clearly on-topic. Used by suggest_reply and by the evaluation, so
    the eval scores exactly what agents are shown."""
    article = next((h for h in hits if h["kind"] == "article"), None)
    past = next((h for h in hits if h["kind"] == "ticket"), None)
    lines = []
    if article:
        picked = _best_sentences(query, [article["body"]], limit=2) \
            if query else [_first_sentences(article["body"], 2)]
        lines.append(" ".join(picked))
    if past and past["body"]:
        picked = _best_sentences(query, [past["body"]], limit=1,
                                 min_score=0.35) if query else []
        if picked:
            lines.append("A similar case was sorted out like this: " + picked[0])
    return "\n\n".join(lines)


def suggest_reply(ticket: Ticket) -> dict:
    hits, retriever = search_with_fallback(
        f"{ticket.subject} {ticket.body}", top_k=4, exclude_ticket_id=ticket.id)
    first_name = ticket.customer.name.split()[0]
    gemini_text = _gemini_reply(ticket, hits)
    if gemini_text:
        text, mode = gemini_text, "gemini"
    else:
        body = compose_answer(hits, query=f"{ticket.subject} {ticket.body}")
        lines = [f"Hi {first_name},"]
        if body:
            lines.append(body)
        lines.append("Reply here if it still does not work and I will take "
                     "it up the same day.")
        text, mode = "\n\n".join(lines), "extractive"
    confidence = round(hits[0]["score"], 3) if hits else 0.0
    return {
        "text": text,
        "mode": mode,
        "retriever": retriever,
        "embedding_model": settings.EMBEDDING_MODEL
        if retriever == EmbeddingRetriever.name else None,
        "confidence": confidence,
        "sources": [{"kind": h["kind"], "id": h["id"], "title": h["title"],
                     "score": h["score"]} for h in hits],
    }


# ----------------------------------------------------------------- analytics

def analytics_summary() -> dict:
    """Pandas over the ticket table. Small data, honest numbers."""
    import pandas as pd

    rows = list(Ticket.objects.values(
        "id", "category", "priority", "status", "created_at", "resolved_at",
        "ai_suggestions_generated", "ai_suggestions_used"))
    if not rows:
        return {"total": 0}
    df = pd.DataFrame(rows)
    df["created_at"] = pd.to_datetime(df["created_at"])
    df["resolved_at"] = pd.to_datetime(df["resolved_at"])
    resolved = df[df["status"] == "resolved"].copy()
    resolved["hours"] = (resolved["resolved_at"] - resolved["created_at"]).dt.total_seconds() / 3600

    by_category = df.groupby("category").size().sort_values(ascending=False)
    by_status = df.groupby("status").size()
    by_priority = df.groupby("priority").size()
    last_14 = df[df["created_at"] >= pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=14)]
    volume = (last_14.groupby(last_14["created_at"].dt.date).size()
              .reindex(pd.date_range(end=pd.Timestamp.now(tz="UTC").date(), periods=14).date,
                       fill_value=0))
    generated = int(df["ai_suggestions_generated"].sum())
    used = int(df["ai_suggestions_used"].sum())

    # Deflection: customer questions the AI answered well enough that no
    # ticket was needed, as a share of settled asks (pending excluded).
    asks = CustomerAsk.objects.exclude(outcome="pending")
    deflected = asks.filter(outcome="deflected").count()
    settled = asks.count()

    # SLA: compliance over tickets whose outcome is decided (answered, or
    # past deadline unanswered). Still-in-window tickets are not counted
    # either way.
    sla_states = [sla_state(t)["state"]
                  for t in Ticket.objects.prefetch_related("messages")]
    sla_met = sla_states.count("met")
    sla_breached = sla_states.count("breached")
    sla_decided = sla_met + sla_breached

    rated = Ticket.objects.filter(csat_rating__isnull=False)
    csat_count = rated.count()
    csat_avg = (round(sum(rated.values_list("csat_rating", flat=True)) / csat_count, 2)
                if csat_count else None)

    return {
        "deflection_rate": round(deflected / settled, 3) if settled else None,
        "deflected_count": deflected,
        "customer_asks_settled": settled,
        "sla_compliance_rate": round(sla_met / sla_decided, 3) if sla_decided else None,
        "sla_breached_count": sla_breached,
        "sla_met_count": sla_met,
        "csat_average": csat_avg,
        "csat_count": csat_count,
        "total": int(len(df)),
        "open": int(by_status.get("open", 0)),
        "pending": int(by_status.get("pending", 0)),
        "resolved": int(by_status.get("resolved", 0)),
        "avg_resolution_hours": round(float(resolved["hours"].mean()), 1) if len(resolved) else None,
        "median_resolution_hours": round(float(resolved["hours"].median()), 1) if len(resolved) else None,
        "by_category": [{"category": k, "count": int(v)} for k, v in by_category.items()],
        "by_priority": [{"priority": k, "count": int(v)} for k, v in by_priority.items()],
        "volume_by_day": [{"date": str(d), "count": int(c)} for d, c in volume.items()],
        "ai_suggestions_generated": generated,
        "ai_suggestions_used": used,
        "ai_usage_rate": round(used / generated, 3) if generated else None,
        "resolution_by_category": [
            {"category": k, "avg_hours": round(float(v), 1)}
            for k, v in resolved.groupby("category")["hours"].mean().sort_values().items()
        ] if len(resolved) else [],
    }


# ------------------------------------------------------------- SLA + CSAT

# First-response SLA policy, in hours, by priority. Documented in README.
SLA_HOURS = {"urgent": 1, "high": 4, "medium": 8, "low": 24}


def first_response_at(ticket):
    """When an agent first replied (internal notes do not count)."""
    times = [m.created_at for m in ticket.messages.all() if m.kind == "agent"]
    return min(times) if times else None


def sla_state(ticket, now=None) -> dict:
    """SLA state for one ticket: met / breached / due_soon / on_track.

    The clock runs from creation to the first agent reply. A ticket that
    was answered in time stays 'met' forever; one answered late (or still
    unanswered past the deadline) is 'breached'.
    """
    from datetime import timedelta

    from django.utils import timezone

    now = now or timezone.now()
    policy = SLA_HOURS.get(ticket.priority, 8)
    deadline = ticket.created_at + timedelta(hours=policy)
    responded = first_response_at(ticket)
    if responded is not None:
        state = "met" if responded <= deadline else "breached"
        minutes_left = None
    else:
        minutes_left = int((deadline - now).total_seconds() // 60)
        if minutes_left < 0:
            state = "breached"
        elif minutes_left <= policy * 60 * 0.25:
            state = "due_soon"
        else:
            state = "on_track"
    return {
        "policy_hours": policy,
        "deadline": deadline.isoformat(),
        "state": state,
        "minutes_left": minutes_left,
        "first_response_at": responded.isoformat() if responded else None,
    }


# ------------------------------------------------------- customer deflection

# Below this cosine score the KB answer is not shown as an instant answer;
# the question goes straight to a human ticket instead. Chosen from real
# scores on the seed KB: on-topic questions land ~0.5-0.65, off-topic
# ones under ~0.35 (see README for the demo numbers).
DEFLECTION_THRESHOLD = 0.45


def customer_answer(question: str) -> dict:
    """Try to answer a customer question from the knowledge base only.

    Resolved tickets are agent context, not customer-facing answers, so
    only articles count here.
    """
    hits, retriever = search_with_fallback(question, top_k=6)
    articles = [h for h in hits if h["kind"] == "article"][:3]
    confidence = articles[0]["score"] if articles else 0.0
    answer = compose_answer(articles, query=question) if articles else ""
    return {
        "answer": answer,
        "confidence": round(confidence, 3),
        "retriever": retriever,
        "confident": bool(answer) and confidence >= DEFLECTION_THRESHOLD,
        "sources": [{"id": h["id"], "title": h["title"], "score": h["score"]}
                    for h in articles],
    }
