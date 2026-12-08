import tempfile
from unittest import mock

from django.core.management import call_command
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from . import services, vectorstore
from .models import Ticket

_QDRANT_TMP = tempfile.mkdtemp(prefix="resolvedesk-qdrant-test-")


@override_settings(QDRANT_PATH=_QDRANT_TMP, QDRANT_URL="")
class ResolveDeskApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed")
        vectorstore.reset_client()
        vectorstore.index_all(recreate=True)

    def setUp(self):
        self.client = APIClient()
        resp = self.client.post("/api/auth/login/", {
            "username": "sushil", "password": "resolvedesk-demo"}, format="json")
        assert resp.status_code == 200, resp.data
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {resp.data['token']}")

    def test_seed_counts(self):
        self.assertEqual(Ticket.objects.count(), 24)
        resp = self.client.get("/api/health/")
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.data["ok"])

    def test_ticket_list_and_filters(self):
        resp = self.client.get("/api/tickets/")
        self.assertEqual(len(resp.data), 24)
        resp = self.client.get("/api/tickets/?status=open")
        self.assertTrue(all(t["status"] == "open" for t in resp.data))
        self.assertGreater(len(resp.data), 0)
        resp = self.client.get("/api/tickets/?assignee=unassigned")
        self.assertTrue(all(t["assignee"] == "" for t in resp.data))
        resp = self.client.get("/api/tickets/?q=refund")
        self.assertGreater(len(resp.data), 0)
        self.assertTrue(any("refund" in t["subject"].lower() for t in resp.data))

    def test_ticket_detail_has_messages(self):
        ticket = Ticket.objects.first()
        resp = self.client.get(f"/api/tickets/{ticket.id}/")
        self.assertEqual(resp.status_code, 200)
        self.assertGreaterEqual(len(resp.data["messages"]), 1)

    def test_create_ticket_gets_prediction(self):
        resp = self.client.post("/api/tickets/", {
            "name": "Test User", "email": "test@example.com",
            "subject": "Refund not received",
            "body": "My refund money is not back in my bank account after return pickup.",
        }, format="json")
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data["predicted_category"], "billing")
        self.assertIsNotNone(resp.data["prediction_confidence"])

    def test_create_ticket_validation(self):
        resp = self.client.post("/api/tickets/", {"name": "x"}, format="json")
        self.assertEqual(resp.status_code, 400)

    def test_reply_resolve_reopen_assign(self):
        ticket = Ticket.objects.filter(status="open").first()
        resp = self.client.post(f"/api/tickets/{ticket.id}/reply/",
                                {"body": "Looking into it now.", "used_ai_suggestion": True},
                                format="json")
        self.assertEqual(resp.status_code, 201)
        ticket.refresh_from_db()
        self.assertEqual(ticket.ai_suggestions_used, 1)
        resp = self.client.post(f"/api/tickets/{ticket.id}/assign/",
                                {"assignee": "meera"}, format="json")
        self.assertEqual(resp.data["assignee"], "Meera")
        self.assertEqual(resp.data["assignee_username"], "meera")
        resp = self.client.post(f"/api/tickets/{ticket.id}/assign/",
                                {"assignee": "Nobody"}, format="json")
        self.assertEqual(resp.status_code, 400)
        resp = self.client.post(f"/api/tickets/{ticket.id}/resolve/", {}, format="json")
        self.assertEqual(resp.data["status"], "resolved")
        self.assertIsNotNone(resp.data["resolved_at"])
        resp = self.client.post(f"/api/tickets/{ticket.id}/reopen/", {}, format="json")
        self.assertEqual(resp.data["status"], "open")

    def test_suggestion_cites_sources(self):
        ticket = Ticket.objects.get(subject__icontains="Refund not received after 7 days")
        resp = self.client.get(f"/api/tickets/{ticket.id}/suggestion/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(resp.data["mode"], ("extractive", "gemini"))
        self.assertGreater(len(resp.data["text"]), 50)
        self.assertGreater(len(resp.data["sources"]), 0)
        self.assertGreater(resp.data["confidence"], 0)
        self.assertEqual(resp.data["retriever"], "embeddings+qdrant")

    def test_similar_tickets(self):
        ticket = Ticket.objects.get(subject__icontains="Refund not received after 7 days")
        resp = self.client.get(f"/api/tickets/{ticket.id}/similar/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["retriever"], "embeddings+qdrant")
        self.assertGreater(len(resp.data["results"]), 0)
        self.assertNotIn(ticket.id, [h["id"] for h in resp.data["results"]])

    def test_analytics(self):
        resp = self.client.get("/api/analytics/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["total"], 24)
        self.assertIsNotNone(resp.data["avg_resolution_hours"])
        self.assertEqual(len(resp.data["volume_by_day"]), 14)
        self.assertGreater(len(resp.data["by_category"]), 0)

    def test_kb(self):
        resp = self.client.get("/api/kb/")
        self.assertEqual(len(resp.data), 8)
        resp = self.client.get(f"/api/kb/{resp.data[0]['id']}/")
        self.assertEqual(resp.status_code, 200)
        self.assertGreater(len(resp.data["body"]), 100)

    def test_classifier_sanity(self):
        result = services.classify("App crashes at checkout",
                                   "The app closes every time I tap pay, Android phone")
        self.assertEqual(result["category"], "bug")
        self.assertGreater(result["confidence"], 0)
        result = services.classify("Exchange size",
                                   "Kurta medium is tight, want large size exchange pickup")
        self.assertEqual(result["category"], "returns")


    def test_semantic_search_beats_keywords(self):
        # Wording deliberately differs from the article text.
        hits, retriever = services.search_with_fallback(
            "application shuts down when I try to pay", top_k=3)
        self.assertEqual(retriever, "embeddings+qdrant")
        self.assertEqual(hits[0]["title"], "App crash and checkout troubleshooting")
        self.assertGreater(hits[0]["score"], 0.4)

    def test_retriever_falls_back_to_tfidf(self):
        with mock.patch.object(vectorstore, "search",
                               side_effect=RuntimeError("qdrant down")):
            hits, retriever = services.search_with_fallback(
                "refund not received bank account", top_k=3)
        self.assertEqual(retriever, "tfidf-fallback")
        self.assertGreater(len(hits), 0)

    def test_eval_endpoints(self):
        resp = self.client.get("/api/eval/latest/")
        self.assertEqual(resp.status_code, 200)
        resp = self.client.post("/api/eval/run/", {}, format="json")
        self.assertEqual(resp.status_code, 201)
        run = resp.data["run"]
        self.assertEqual(run["method"], "ragas-style-local")
        self.assertEqual(run["metrics"]["questions"], 14)
        self.assertEqual(len(run["results"]), 14)
        for key in ("faithfulness", "answer_relevancy",
                    "context_precision", "context_recall"):
            self.assertGreaterEqual(run["metrics"][key], 0)
            self.assertLessEqual(run["metrics"][key], 1)
        resp = self.client.get("/api/eval/latest/")
        self.assertEqual(resp.data["run"]["id"], run["id"])


@override_settings(QDRANT_PATH=_QDRANT_TMP, QDRANT_URL="")
class AuthTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed")

    def test_logged_out_api_is_rejected(self):
        client = APIClient()
        for path in ("/api/tickets/", "/api/analytics/", "/api/kb/",
                     "/api/eval/latest/", "/api/agents/", "/api/auth/me/"):
            self.assertEqual(client.get(path).status_code, 401, path)
        # Health stays public for container/uptime checks.
        self.assertEqual(client.get("/api/health/").status_code, 200)

    def test_wrong_password_fails_gracefully(self):
        client = APIClient()
        resp = client.post("/api/auth/login/", {
            "username": "sushil", "password": "wrong-password"}, format="json")
        self.assertEqual(resp.status_code, 401)
        self.assertIn("Wrong username or password", resp.data["detail"])

    def test_login_me_agents_and_logout(self):
        client = APIClient()
        resp = client.post("/api/auth/login/", {
            "username": "meera", "password": "resolvedesk-demo"}, format="json")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["user"]["name"], "Meera")
        client.credentials(HTTP_AUTHORIZATION=f"Token {resp.data['token']}")
        resp = client.get("/api/auth/me/")
        self.assertEqual(resp.data["username"], "meera")
        resp = client.get("/api/agents/")
        self.assertEqual({a["username"] for a in resp.data},
                         {"sushil", "meera"})
        resp = client.get("/api/tickets/?assignee=me")
        self.assertTrue(all(t["assignee_username"] == "meera"
                            for t in resp.data))
        resp = client.post("/api/auth/logout/", {}, format="json")
        self.assertEqual(resp.status_code, 200)
        # Token is dead after logout.
        self.assertEqual(client.get("/api/tickets/").status_code, 401)


@override_settings(QDRANT_PATH=_QDRANT_TMP, QDRANT_URL="")
class PremiumFeatureTests(TestCase):
    """Customer deflection, internal notes, macros, SLA, CSAT, KB editor."""

    @classmethod
    def setUpTestData(cls):
        call_command("seed")
        vectorstore.reset_client()
        vectorstore.index_all(recreate=True)

    def setUp(self):
        self.client = APIClient()
        resp = self.client.post("/api/auth/login/", {
            "username": "sushil", "password": "resolvedesk-demo"}, format="json")
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {resp.data['token']}")
        self.public = APIClient()  # no credentials: the customer side

    # -- customer deflection -------------------------------------------
    def test_customer_ask_deflects_confident_answer(self):
        resp = self.public.post("/api/customer/ask/", {
            "name": "Demo Customer", "email": "demo@example.com",
            "question": "How long does a refund take to come back to my bank account?",
        }, format="json")
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.data["deflected_candidate"])
        self.assertGreaterEqual(resp.data["confidence"],
                                services.DEFLECTION_THRESHOLD)
        self.assertIn("working days", resp.data["answer"])
        ask_id = resp.data["ask_id"]
        before = Ticket.objects.count()
        resp = self.public.post(f"/api/customer/ask/{ask_id}/settle/", {
            "email": "demo@example.com", "solved": True}, format="json")
        self.assertEqual(resp.data["outcome"], "deflected")
        self.assertEqual(Ticket.objects.count(), before)  # no ticket created

    def test_customer_ask_not_solved_creates_ticket(self):
        resp = self.public.post("/api/customer/ask/", {
            "name": "Demo Customer", "email": "demo2@example.com",
            "question": "Can I exchange the size of my kurta for free?",
        }, format="json")
        self.assertTrue(resp.data["deflected_candidate"])
        resp = self.public.post(
            f"/api/customer/ask/{resp.data['ask_id']}/settle/",
            {"email": "demo2@example.com", "solved": False}, format="json")
        self.assertEqual(resp.status_code, 201)
        ticket = Ticket.objects.get(id=resp.data["ticket_id"])
        self.assertEqual(ticket.customer.email, "demo2@example.com")
        self.assertTrue(ticket.predicted_category)  # classifier ran

    def test_customer_ask_low_confidence_goes_to_ticket(self):
        resp = self.public.post("/api/customer/ask/", {
            "name": "Demo Customer", "email": "demo3@example.com",
            "question": "Do you deliver to pin code 841226 in my village?",
        }, format="json")
        self.assertEqual(resp.status_code, 201)
        self.assertFalse(resp.data["deflected_candidate"])
        self.assertTrue(Ticket.objects.filter(id=resp.data["ticket_id"]).exists())

    def test_public_endpoints_do_not_leak_agent_data(self):
        for path in ("/api/tickets/", "/api/analytics/", "/api/kb/",
                     "/api/macros/", "/api/agents/"):
            self.assertEqual(self.public.get(path).status_code, 401, path)
        # Validation on the public ask endpoint.
        resp = self.public.post("/api/customer/ask/", {
            "name": "x", "email": "not-an-email", "question": "hi"}, format="json")
        self.assertEqual(resp.status_code, 400)

    # -- internal notes --------------------------------------------------
    def test_internal_note_hidden_from_customer(self):
        ticket = Ticket.objects.filter(status="open").first()
        resp = self.client.post(f"/api/tickets/{ticket.id}/note/",
                                {"body": "Warehouse confirmed the delay, do not promise Friday."},
                                format="json")
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data["kind"], "internal_note")
        # Agent sees it in the thread...
        resp = self.client.get(f"/api/tickets/{ticket.id}/")
        kinds = [m["kind"] for m in resp.data["messages"]]
        self.assertIn("internal_note", kinds)
        # ...the customer never does.
        resp = self.public.get(
            f"/api/customer/tickets/{ticket.id}/?email={ticket.customer.email}")
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn("internal_note",
                         [m["kind"] for m in resp.data["messages"]])
        self.assertNotIn("Warehouse confirmed", str(resp.data))
        # Wrong email cannot view the ticket at all.
        resp = self.public.get(
            f"/api/customer/tickets/{ticket.id}/?email=someone@else.com")
        self.assertEqual(resp.status_code, 404)

    # -- macros ----------------------------------------------------------
    def test_macro_crud(self):
        resp = self.client.get("/api/macros/")
        self.assertEqual(len(resp.data), 5)
        resp = self.client.post("/api/macros/", {
            "title": "Test macro", "body": "Thanks for writing in.",
            "category": "orders"}, format="json")
        self.assertEqual(resp.status_code, 201)
        macro_id = resp.data["id"]
        resp = self.client.delete(f"/api/macros/{macro_id}/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(self.client.get("/api/macros/").data), 5)
        resp = self.client.post("/api/macros/", {"title": "x"}, format="json")
        self.assertEqual(resp.status_code, 400)

    # -- SLA -------------------------------------------------------------
    def test_sla_states(self):
        from datetime import timedelta

        from django.utils import timezone

        from .models import Customer, Message
        customer = Customer.objects.first()
        now = timezone.now()
        # Urgent, unanswered for 3h -> breached (policy 1h).
        late = Ticket.objects.create(
            customer=customer, subject="SLA late", body="x", priority="urgent",
            created_at=now - timedelta(hours=3))
        self.assertEqual(services.sla_state(late, now=now)["state"], "breached")
        # High, answered in 1h -> met (policy 4h).
        met = Ticket.objects.create(
            customer=customer, subject="SLA met", body="x", priority="high",
            created_at=now - timedelta(hours=5))
        Message.objects.create(ticket=met, kind="agent", author="Sushil",
                               body="On it", created_at=now - timedelta(hours=4))
        self.assertEqual(services.sla_state(met, now=now)["state"], "met")
        # Internal notes do not stop the SLA clock.
        noted = Ticket.objects.create(
            customer=customer, subject="SLA noted", body="x", priority="urgent",
            created_at=now - timedelta(hours=3))
        Message.objects.create(ticket=noted, kind="internal_note", author="Sushil",
                               body="checking", created_at=now - timedelta(hours=2))
        self.assertEqual(services.sla_state(noted, now=now)["state"], "breached")
        # Serializer exposes it.
        resp = self.client.get(f"/api/tickets/{late.id}/")
        self.assertEqual(resp.data["sla"]["state"], "breached")
        self.assertEqual(resp.data["sla"]["policy_hours"], 1)

    # -- CSAT ------------------------------------------------------------
    def test_csat_submit_and_analytics(self):
        ticket = Ticket.objects.filter(status="resolved").first()
        resp = self.public.post(f"/api/customer/tickets/{ticket.id}/csat/", {
            "email": ticket.customer.email, "rating": 5,
            "comment": "Quick and clear."}, format="json")
        self.assertEqual(resp.status_code, 200)
        ticket.refresh_from_db()
        self.assertEqual(ticket.csat_rating, 5)
        # Wrong email and bad rating are rejected.
        resp = self.public.post(f"/api/customer/tickets/{ticket.id}/csat/", {
            "email": "someone@else.com", "rating": 5}, format="json")
        self.assertEqual(resp.status_code, 404)
        resp = self.public.post(f"/api/customer/tickets/{ticket.id}/csat/", {
            "email": ticket.customer.email, "rating": 9}, format="json")
        self.assertEqual(resp.status_code, 400)
        # Open tickets cannot be rated.
        open_ticket = Ticket.objects.filter(status="open").first()
        resp = self.public.post(f"/api/customer/tickets/{open_ticket.id}/csat/", {
            "email": open_ticket.customer.email, "rating": 4}, format="json")
        self.assertEqual(resp.status_code, 400)
        resp = self.client.get("/api/analytics/")
        self.assertGreater(resp.data["csat_count"], 0)
        self.assertGreater(resp.data["csat_average"], 3)
        self.assertIsNotNone(resp.data["deflection_rate"])
        self.assertIsNotNone(resp.data["sla_compliance_rate"])
        self.assertGreaterEqual(resp.data["sla_breached_count"], 1)

    # -- KB editor -------------------------------------------------------
    def test_kb_create_edit_delete_reindexes(self):
        resp = self.client.post("/api/kb/create/", {
            "title": "Monsoon delivery delays in Patna",
            "category": "orders",
            "body": "During heavy monsoon rain in Patna, deliveries near the "
                    "Ganga ghats can take two extra days. Boats are not used; "
                    "vans reroute through the ring road.",
        }, format="json")
        self.assertEqual(resp.status_code, 201)
        article_id = resp.data["id"]
        self.assertIsNotNone(resp.data["indexed_at"])
        # The new article is retrievable immediately, by meaning.
        result = services.customer_answer(
            "Will monsoon rain in Patna delay my delivery near the ghat?")
        self.assertTrue(result["sources"])
        self.assertEqual(result["sources"][0]["id"], article_id)
        # Edit re-indexes; delete removes from search.
        resp = self.client.put(f"/api/kb/{article_id}/", {
            "title": "Monsoon delivery delays in Patna", "category": "orders",
            "body": "Monsoon deliveries in Patna now run on schedule again.",
        }, format="json")
        self.assertEqual(resp.status_code, 200)
        self.assertIsNotNone(resp.data["indexed_at"])
        resp = self.client.delete(f"/api/kb/{article_id}/")
        self.assertEqual(resp.status_code, 200)
        hits, _ = services.search_with_fallback(
            "monsoon rain Patna ganga ghat delivery boats ring road", top_k=6)
        self.assertNotIn(article_id, [h["id"] for h in hits if h["kind"] == "article"])
