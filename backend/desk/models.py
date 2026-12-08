from django.conf import settings
from django.db import models
from django.utils import timezone


class Customer(models.Model):
    name = models.CharField(max_length=120)
    email = models.EmailField(unique=True)
    city = models.CharField(max_length=80, blank=True)

    def __str__(self):
        return self.name


class Ticket(models.Model):
    CATEGORIES = [(c, c.title()) for c in ("billing", "bug", "orders", "returns", "account")]
    PRIORITIES = [(p, p.title()) for p in ("low", "medium", "high", "urgent")]
    STATUSES = [(s, s.title()) for s in ("open", "pending", "resolved")]
    SENTIMENTS = [(s, s.title()) for s in ("calm", "neutral", "frustrated", "angry")]

    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="tickets")
    subject = models.CharField(max_length=200)
    body = models.TextField()
    category = models.CharField(max_length=20, choices=CATEGORIES, default="orders")
    priority = models.CharField(max_length=10, choices=PRIORITIES, default="medium")
    status = models.CharField(max_length=10, choices=STATUSES, default="open")
    sentiment = models.CharField(max_length=12, choices=SENTIMENTS, default="neutral")
    # Phase 3: assignees are real Django users (agents), not free text.
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="assigned_tickets")
    # What the classifier predicted when the ticket arrived (kept for honesty:
    # the agent can see it was a prediction, and how sure the model was).
    predicted_category = models.CharField(max_length=20, blank=True, default="")
    predicted_priority = models.CharField(max_length=10, blank=True, default="")
    prediction_confidence = models.FloatField(null=True, blank=True)
    ai_suggestions_generated = models.IntegerField(default=0)
    ai_suggestions_used = models.IntegerField(default=0)
    # CSAT: customer rating after resolution (1-5), via the public
    # customer page. Null until the customer rates.
    csat_rating = models.IntegerField(null=True, blank=True)
    csat_comment = models.TextField(blank=True, default="")
    csat_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"#{self.pk} {self.subject}"

    @property
    def assignee_name(self):
        if not self.assignee_id:
            return ""
        return self.assignee.first_name or self.assignee.username

    @property
    def resolution_hours(self):
        if self.resolved_at and self.created_at:
            return round((self.resolved_at - self.created_at).total_seconds() / 3600, 2)
        return None


class Message(models.Model):
    # internal_note: agent-only, never returned by customer endpoints.
    KINDS = [(k, k.title()) for k in
             ("customer", "agent", "ai_draft", "internal_note")]
    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="messages")
    kind = models.CharField(max_length=20, choices=KINDS)
    author = models.CharField(max_length=120)
    body = models.TextField()
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["created_at"]


class KnowledgeArticle(models.Model):
    title = models.CharField(max_length=200)
    category = models.CharField(max_length=20, default="orders")
    body = models.TextField()
    updated_at = models.DateTimeField(auto_now=True)
    # When this article was last embedded into Qdrant. Null means the
    # vector index does not have the current text (UI says so honestly).
    indexed_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return self.title


class Macro(models.Model):
    """A canned reply agents insert into the reply box and edit before sending."""

    title = models.CharField(max_length=120)
    body = models.TextField()
    category = models.CharField(max_length=20, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["title"]

    def __str__(self):
        return self.title


class CustomerAsk(models.Model):
    """One question from the public customer page.

    The AI answers from the knowledge base first. If the customer says
    that solved it, the ask is deflected (no ticket). Otherwise it
    becomes a real ticket. Either way the outcome is recorded so the
    deflection rate in analytics is a measured number, not a guess.
    """

    name = models.CharField(max_length=120)
    email = models.EmailField()
    question = models.TextField()
    answer = models.TextField(blank=True, default="")
    confidence = models.FloatField(default=0)
    retriever = models.CharField(max_length=60, blank=True, default="")
    # pending (answer shown, waiting) / deflected / ticket_created
    outcome = models.CharField(max_length=20, default="pending")
    ticket = models.ForeignKey(Ticket, null=True, blank=True,
                               on_delete=models.SET_NULL, related_name="customer_asks")
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]


class EvalRun(models.Model):
    """One run of the AI-quality evaluation over the fixed question set."""

    created_at = models.DateTimeField(auto_now_add=True)
    method = models.CharField(max_length=60, default="ragas-style-local")
    retriever = models.CharField(max_length=60, default="")
    embedding_model = models.CharField(max_length=120, default="")
    metrics = models.JSONField(default=dict)  # averaged scores

    class Meta:
        ordering = ["-created_at"]


class EvalResult(models.Model):
    run = models.ForeignKey(EvalRun, on_delete=models.CASCADE, related_name="results")
    question = models.TextField()
    ground_truth = models.TextField()
    answer = models.TextField()
    sources = models.JSONField(default=list)
    faithfulness = models.FloatField()
    answer_relevancy = models.FloatField()
    context_precision = models.FloatField()
    context_recall = models.FloatField()

    class Meta:
        ordering = ["id"]
