from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from desk.agents import ensure_demo_agents
from desk.models import (Customer, CustomerAsk, KnowledgeArticle, Macro,
                         Message, Ticket)
from desk.seed_data import ARTICLES, CSAT_SEED, CUSTOMER_ASKS_SEED, MACROS, TICKETS


class Command(BaseCommand):
    help = "Seed demo data: agent users, KB articles, customers, tickets."

    def handle(self, *args, **options):
        agents = ensure_demo_agents()  # demo login users, see desk/agents.py
        if Ticket.objects.exists():
            self.stdout.write("Already seeded, skipping. Delete db.sqlite3 to reseed.")
            return
        for title, category, body in ARTICLES:
            KnowledgeArticle.objects.create(title=title, category=category, body=body)
        for title, category, body in MACROS:
            Macro.objects.create(title=title, category=category, body=body)
        now = timezone.now()
        for (name, email, city, subject, body, category, priority, status,
             sentiment, assignee, days_ago, resolution_hours, reply) in TICKETS:
            customer, _ = Customer.objects.get_or_create(
                email=email, defaults={"name": name, "city": city})
            created = now - timedelta(days=days_ago)
            ticket = Ticket.objects.create(
                customer=customer, subject=subject, body=body, category=category,
                priority=priority, status=status, sentiment=sentiment,
                assignee=agents.get(assignee), created_at=created,
                resolved_at=(created + timedelta(hours=resolution_hours)
                             if resolution_hours else None),
                ai_suggestions_generated=1 if reply else 0,
                ai_suggestions_used=1 if reply and status == "resolved" else 0)
            Message.objects.create(ticket=ticket, kind="customer", author=name,
                                   body=body, created_at=created)
            if reply:
                # First response inside the SLA window for most tickets;
                # a couple of resolved ones deliberately breached, so the
                # analytics compliance number is honest, not 100%.
                delay = {"urgent": 0.5, "high": 2, "medium": 4, "low": 10}[priority]
                if subject in ("Wishlist items disappeared",
                               "Refund to closed account"):
                    delay = {"urgent": 3, "high": 9, "medium": 12, "low": 30}[priority]
                Message.objects.create(
                    ticket=ticket, kind="agent", author=assignee or "Support",
                    body=reply, created_at=created + timedelta(hours=delay))
        resolved = list(Ticket.objects.filter(status="resolved").order_by("id"))
        for ticket, rating in zip(resolved, CSAT_SEED):
            ticket.csat_rating = rating
            ticket.csat_at = ticket.resolved_at + timedelta(hours=5)
            ticket.save(update_fields=["csat_rating", "csat_at"])
        for i, (question, outcome, confidence) in enumerate(CUSTOMER_ASKS_SEED):
            CustomerAsk.objects.create(
                name="Help page visitor", email=f"visitor{i + 1}@example.com",
                question=question, outcome=outcome, confidence=confidence,
                retriever="embeddings+qdrant",
                created_at=now - timedelta(days=i + 1))
        self.stdout.write(self.style.SUCCESS(
            f"Seeded {len(agents)} agents, {len(ARTICLES)} articles, "
            f"{len(TICKETS)} tickets, {len(MACROS)} macros."))
