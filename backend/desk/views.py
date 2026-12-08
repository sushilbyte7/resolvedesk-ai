from django.contrib.auth import authenticate, get_user_model
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from . import evaluation, services, vectorstore
from .models import (Customer, CustomerAsk, EvalRun, KnowledgeArticle, Macro,
                     Message, Ticket)
from .serializers import (KnowledgeArticleSerializer, MacroSerializer,
                          MessageSerializer, TicketDetailSerializer,
                          TicketListSerializer)


def _user_payload(user):
    return {"username": user.username,
            "name": user.first_name or user.username,
            "email": user.email}


@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):
    return Response({"ok": True, "tickets": Ticket.objects.count()})


@api_view(["POST"])
@permission_classes([AllowAny])
def auth_login(request):
    username = (request.data.get("username") or "").strip()
    password = request.data.get("password") or ""
    user = authenticate(username=username, password=password)
    if user is None:
        return Response({"detail": "Wrong username or password."},
                        status=status.HTTP_401_UNAUTHORIZED)
    token, _ = Token.objects.get_or_create(user=user)
    return Response({"token": token.key, "user": _user_payload(user)})


@api_view(["POST"])
def auth_logout(request):
    Token.objects.filter(user=request.user).delete()
    return Response({"ok": True})


@api_view(["GET"])
def auth_me(request):
    return Response(_user_payload(request.user))


@api_view(["GET"])
def agents(request):
    users = get_user_model().objects.filter(is_active=True).order_by("first_name")
    return Response([_user_payload(u) for u in users])


@api_view(["GET", "POST"])
def tickets(request):
    if request.method == "POST":
        data = request.data
        name = (data.get("name") or "").strip()
        email = (data.get("email") or "").strip()
        subject = (data.get("subject") or "").strip()
        body = (data.get("body") or "").strip()
        if not (name and email and subject and body):
            return Response({"detail": "name, email, subject and body are required"},
                            status=status.HTTP_400_BAD_REQUEST)
        customer, _ = Customer.objects.get_or_create(
            email=email, defaults={"name": name, "city": data.get("city", "")})
        prediction = services.classify(subject, body)
        ticket = Ticket.objects.create(
            customer=customer, subject=subject, body=body,
            category=prediction["category"], priority=prediction["priority"],
            predicted_category=prediction["category"],
            predicted_priority=prediction["priority"],
            prediction_confidence=prediction["confidence"])
        Message.objects.create(ticket=ticket, kind="customer", author=name, body=body)
        return Response(TicketDetailSerializer(ticket).data,
                        status=status.HTTP_201_CREATED)

    qs = Ticket.objects.select_related("customer", "assignee").prefetch_related("messages")
    status_filter = request.query_params.get("status")
    if status_filter and status_filter != "all":
        qs = qs.filter(status=status_filter)
    assignee = request.query_params.get("assignee")
    if assignee == "unassigned":
        qs = qs.filter(assignee__isnull=True)
    elif assignee == "me":
        qs = qs.filter(assignee=request.user)
    elif assignee:
        qs = qs.filter(Q(assignee__username=assignee)
                       | Q(assignee__first_name=assignee))
    category = request.query_params.get("category")
    if category and category != "all":
        qs = qs.filter(category=category)
    q = (request.query_params.get("q") or "").strip()
    if q:
        qs = qs.filter(Q(subject__icontains=q) | Q(body__icontains=q)
                       | Q(customer__name__icontains=q) | Q(customer__email__icontains=q))
    return Response(TicketListSerializer(qs, many=True).data)


@api_view(["GET"])
def ticket_detail(request, pk):
    ticket = get_object_or_404(Ticket.objects.select_related("customer")
                               .prefetch_related("messages"), pk=pk)
    return Response(TicketDetailSerializer(ticket).data)


@api_view(["POST"])
def ticket_reply(request, pk):
    ticket = get_object_or_404(Ticket, pk=pk)
    body = (request.data.get("body") or "").strip()
    if not body:
        return Response({"detail": "body is required"}, status=status.HTTP_400_BAD_REQUEST)
    message = Message.objects.create(
        ticket=ticket, kind="agent",
        author=request.user.first_name or request.user.username, body=body)
    if request.data.get("used_ai_suggestion"):
        ticket.ai_suggestions_used += 1
        ticket.save(update_fields=["ai_suggestions_used"])
    return Response(MessageSerializer(message).data, status=status.HTTP_201_CREATED)


@api_view(["POST"])
def ticket_resolve(request, pk):
    ticket = get_object_or_404(Ticket, pk=pk)
    ticket.status = "resolved"
    ticket.resolved_at = timezone.now()
    ticket.save(update_fields=["status", "resolved_at"])
    _index_quietly(ticket)  # now searchable as a similar resolved ticket
    return Response(TicketDetailSerializer(ticket).data)


@api_view(["POST"])
def ticket_reopen(request, pk):
    ticket = get_object_or_404(Ticket, pk=pk)
    ticket.status = "open"
    ticket.resolved_at = None
    ticket.save(update_fields=["status", "resolved_at"])
    _index_quietly(ticket)  # no longer resolved: drop from the index
    return Response(TicketDetailSerializer(ticket).data)


@api_view(["POST"])
def ticket_assign(request, pk):
    ticket = get_object_or_404(Ticket, pk=pk)
    assignee = (request.data.get("assignee") or "").strip()
    if assignee == "":
        ticket.assignee = None
    else:
        user = get_user_model().objects.filter(
            Q(username=assignee) | Q(first_name=assignee),
            is_active=True).first()
        if user is None:
            return Response({"detail": "No agent with that username."},
                            status=status.HTTP_400_BAD_REQUEST)
        ticket.assignee = user
    ticket.save(update_fields=["assignee"])
    return Response(TicketDetailSerializer(ticket).data)


@api_view(["GET"])
def ticket_suggestion(request, pk):
    ticket = get_object_or_404(Ticket.objects.select_related("customer"), pk=pk)
    result = services.suggest_reply(ticket)
    ticket.ai_suggestions_generated += 1
    ticket.save(update_fields=["ai_suggestions_generated"])
    return Response(result)


def _index_quietly(ticket):
    try:
        vectorstore.index_ticket(ticket)
    except Exception:
        pass  # retrieval falls back to TF-IDF; resolving must never fail


@api_view(["GET"])
def ticket_similar(request, pk):
    ticket = get_object_or_404(Ticket, pk=pk)
    hits, retriever = services.similar_tickets(ticket)
    return Response({
        "retriever": retriever,
        "results": [{"id": h["id"], "title": h["title"], "score": h["score"],
                     "resolution_hours": h.get("resolution_hours")} for h in hits],
    })


@api_view(["GET"])
def analytics(request):
    return Response(services.analytics_summary())


@api_view(["GET"])
def kb_list(request):
    return Response(KnowledgeArticleSerializer(
        KnowledgeArticle.objects.all().order_by("category", "title"), many=True).data)


@api_view(["GET"])
def kb_detail(request, pk):
    article = get_object_or_404(KnowledgeArticle, pk=pk)
    return Response(KnowledgeArticleSerializer(article).data)


@api_view(["GET"])
def eval_latest(request):
    run = EvalRun.objects.prefetch_related("results").first()
    if run is None:
        return Response({"run": None, "runs_total": 0})
    return Response({"run": evaluation.serialize_run(run),
                     "runs_total": EvalRun.objects.count()})


@api_view(["POST"])
def eval_run(request):
    try:
        run = evaluation.run_evaluation()
    except Exception as exc:
        return Response({"detail": f"Evaluation failed: {exc}"},
                        status=status.HTTP_503_SERVICE_UNAVAILABLE)
    return Response({"run": evaluation.serialize_run(run),
                     "runs_total": EvalRun.objects.count()},
                    status=status.HTTP_201_CREATED)


# ---------------------------------------------------------- internal notes

@api_view(["POST"])
def ticket_note(request, pk):
    """Agent-only note. Stored as a message kind the customer endpoints
    never return."""
    ticket = get_object_or_404(Ticket, pk=pk)
    body = (request.data.get("body") or "").strip()
    if not body:
        return Response({"detail": "body is required"}, status=status.HTTP_400_BAD_REQUEST)
    message = Message.objects.create(
        ticket=ticket, kind="internal_note",
        author=request.user.first_name or request.user.username, body=body)
    return Response(MessageSerializer(message).data, status=status.HTTP_201_CREATED)


# ------------------------------------------------------------------ macros

@api_view(["GET", "POST"])
def macros(request):
    if request.method == "POST":
        title = (request.data.get("title") or "").strip()
        body = (request.data.get("body") or "").strip()
        if not (title and body):
            return Response({"detail": "title and body are required"},
                            status=status.HTTP_400_BAD_REQUEST)
        macro = Macro.objects.create(
            title=title[:120], body=body,
            category=(request.data.get("category") or "").strip()[:20])
        return Response(MacroSerializer(macro).data, status=status.HTTP_201_CREATED)
    return Response(MacroSerializer(Macro.objects.all(), many=True).data)


@api_view(["DELETE"])
def macro_detail(request, pk):
    macro = get_object_or_404(Macro, pk=pk)
    macro.delete()
    return Response({"ok": True})


# ------------------------------------------------------------- KB editor

def _index_article_quietly(article):
    """Embed + upsert one article into Qdrant; record indexed_at honestly
    (cleared if indexing failed, so the UI never claims stale = indexed)."""
    try:
        vectorstore.index_article(article)
        article.indexed_at = timezone.now()
    except Exception:
        import logging
        logging.getLogger(__name__).exception("KB indexing failed")
        article.indexed_at = None
    article.save(update_fields=["indexed_at"])


@api_view(["POST"])
def kb_create(request):
    title = (request.data.get("title") or "").strip()
    body = (request.data.get("body") or "").strip()
    category = (request.data.get("category") or "orders").strip()
    if not (title and body):
        return Response({"detail": "title and body are required"},
                        status=status.HTTP_400_BAD_REQUEST)
    if category not in dict(Ticket.CATEGORIES):
        return Response({"detail": "unknown category"}, status=status.HTTP_400_BAD_REQUEST)
    article = KnowledgeArticle.objects.create(
        title=title[:200], body=body, category=category)
    _index_article_quietly(article)
    return Response(KnowledgeArticleSerializer(article).data,
                    status=status.HTTP_201_CREATED)


@api_view(["GET", "PUT", "DELETE"])
def kb_article(request, pk):
    article = get_object_or_404(KnowledgeArticle, pk=pk)
    if request.method == "GET":
        return Response(KnowledgeArticleSerializer(article).data)
    if request.method == "DELETE":
        article_id = article.id
        article.delete()
        try:
            vectorstore.delete_article(article_id)
        except Exception:
            pass
        return Response({"ok": True})
    title = (request.data.get("title") or "").strip()
    body = (request.data.get("body") or "").strip()
    category = (request.data.get("category") or article.category).strip()
    if not (title and body):
        return Response({"detail": "title and body are required"},
                        status=status.HTTP_400_BAD_REQUEST)
    if category not in dict(Ticket.CATEGORIES):
        return Response({"detail": "unknown category"}, status=status.HTTP_400_BAD_REQUEST)
    article.title, article.body, article.category = title[:200], body, category
    article.save()
    _index_article_quietly(article)
    return Response(KnowledgeArticleSerializer(article).data)


# ------------------------------------------- public customer side (no login)
# Narrowly scoped on purpose: ask a question, settle an ask, view/rate
# your own ticket by id + email. No ticket list, no agent data, and
# internal notes / AI drafts are filtered out of every response here.

import re as _re

_EMAIL_RE = _re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _rate_limited(request, bucket, limit=30, window=3600):
    """Simple per-IP+email throttle for the public endpoints."""
    from django.core.cache import cache

    ident = f"{bucket}:{request.META.get('REMOTE_ADDR', '')}:" \
            f"{(request.data.get('email') or '').strip().lower()}"
    count = cache.get(ident, 0)
    if count >= limit:
        return True
    cache.set(ident, count + 1, window)
    return False


def _create_customer_ticket(name, email, question):
    customer, _ = Customer.objects.get_or_create(
        email=email, defaults={"name": name})
    subject = question.strip().split("\n")[0][:80]
    prediction = services.classify(subject, question)
    ticket = Ticket.objects.create(
        customer=customer, subject=subject, body=question,
        category=prediction["category"], priority=prediction["priority"],
        predicted_category=prediction["category"],
        predicted_priority=prediction["priority"],
        prediction_confidence=prediction["confidence"])
    Message.objects.create(ticket=ticket, kind="customer", author=name, body=question)
    return ticket


@api_view(["POST"])
@permission_classes([AllowAny])
def customer_ask(request):
    name = (request.data.get("name") or "").strip()
    email = (request.data.get("email") or "").strip().lower()
    question = (request.data.get("question") or "").strip()
    if not name or len(name) > 120 or not _EMAIL_RE.match(email) \
            or not (10 <= len(question) <= 2000):
        return Response(
            {"detail": "name, a valid email and a question (10-2000 chars) are required"},
            status=status.HTTP_400_BAD_REQUEST)
    if _rate_limited(request, "ask"):
        return Response({"detail": "Too many questions for now. Try again later."},
                        status=status.HTTP_429_TOO_MANY_REQUESTS)
    result = services.customer_answer(question)
    ask = CustomerAsk.objects.create(
        name=name, email=email, question=question, answer=result["answer"],
        confidence=result["confidence"], retriever=result["retriever"])
    if result["confident"]:
        return Response({
            "ask_id": ask.id, "deflected_candidate": True,
            "answer": result["answer"], "sources": result["sources"],
            "confidence": result["confidence"], "retriever": result["retriever"],
        })
    # Not confident enough to answer instantly: a human gets it, honestly.
    ticket = _create_customer_ticket(name, email, question)
    ask.outcome = "ticket_created"
    ask.ticket = ticket
    ask.save(update_fields=["outcome", "ticket"])
    return Response({
        "ask_id": ask.id, "deflected_candidate": False,
        "ticket_id": ticket.id, "confidence": result["confidence"],
        "message": "I could not find a confident answer, so I have created "
                   "a ticket for our support team.",
    }, status=status.HTTP_201_CREATED)


@api_view(["POST"])
@permission_classes([AllowAny])
def customer_ask_settle(request, pk):
    """Customer says whether the instant answer solved it."""
    ask = get_object_or_404(CustomerAsk, pk=pk)
    email = (request.data.get("email") or "").strip().lower()
    if email != ask.email:
        return Response({"detail": "email does not match this question"},
                        status=status.HTTP_403_FORBIDDEN)
    if ask.outcome != "pending":
        return Response({"outcome": ask.outcome,
                         "ticket_id": ask.ticket_id})
    if request.data.get("solved"):
        ask.outcome = "deflected"
        ask.save(update_fields=["outcome"])
        return Response({"outcome": "deflected", "ticket_id": None})
    ticket = _create_customer_ticket(ask.name, ask.email, ask.question)
    ask.outcome = "ticket_created"
    ask.ticket = ticket
    ask.save(update_fields=["outcome", "ticket"])
    return Response({"outcome": "ticket_created", "ticket_id": ticket.id},
                    status=status.HTTP_201_CREATED)


def _customer_ticket_or_404(pk, email):
    ticket = get_object_or_404(
        Ticket.objects.select_related("customer").prefetch_related("messages"), pk=pk)
    if not email or email.strip().lower() != ticket.customer.email.lower():
        return None
    return ticket


@api_view(["GET"])
@permission_classes([AllowAny])
def customer_ticket(request, pk):
    """A customer viewing their own ticket. Internal notes and AI drafts
    are never included."""
    ticket = _customer_ticket_or_404(pk, request.query_params.get("email", ""))
    if ticket is None:
        return Response({"detail": "ticket not found for that email"},
                        status=status.HTTP_404_NOT_FOUND)
    messages = [m for m in ticket.messages.all()
                if m.kind in ("customer", "agent")]
    return Response({
        "id": ticket.id, "subject": ticket.subject, "status": ticket.status,
        "created_at": ticket.created_at, "resolved_at": ticket.resolved_at,
        "csat_rating": ticket.csat_rating,
        "messages": MessageSerializer(messages, many=True).data,
    })


@api_view(["POST"])
@permission_classes([AllowAny])
def customer_csat(request, pk):
    ticket = _customer_ticket_or_404(pk, request.data.get("email", ""))
    if ticket is None:
        return Response({"detail": "ticket not found for that email"},
                        status=status.HTTP_404_NOT_FOUND)
    if ticket.status != "resolved":
        return Response({"detail": "ticket is not resolved yet"},
                        status=status.HTTP_400_BAD_REQUEST)
    rating = request.data.get("rating")
    if rating not in (1, 2, 3, 4, 5):
        return Response({"detail": "rating must be 1 to 5"},
                        status=status.HTTP_400_BAD_REQUEST)
    ticket.csat_rating = rating
    ticket.csat_comment = (request.data.get("comment") or "").strip()[:500]
    ticket.csat_at = timezone.now()
    ticket.save(update_fields=["csat_rating", "csat_comment", "csat_at"])
    return Response({"ok": True, "csat_rating": ticket.csat_rating})
