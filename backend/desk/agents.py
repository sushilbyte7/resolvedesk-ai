"""Demo agent accounts.

ResolveDesk ships with two seeded agents so the login page works out of
the box. The password below is a public demo credential for local/demo
use only — it is documented in the README on purpose. Change it (or
delete these users) before any real deployment.
"""
from django.contrib.auth import get_user_model

DEMO_PASSWORD = "resolvedesk-demo"

DEMO_AGENTS = [
    # username, first name, email
    ("sushil", "Sushil", "sushil@resolvedesk.example"),
    ("meera", "Meera", "meera@resolvedesk.example"),
]


def ensure_demo_agents():
    """Create the demo agents if missing; return {first_name: user}."""
    User = get_user_model()
    agents = {}
    for username, first_name, email in DEMO_AGENTS:
        user, created = User.objects.get_or_create(
            username=username,
            defaults={"first_name": first_name, "email": email})
        if created:
            user.set_password(DEMO_PASSWORD)
            user.save(update_fields=["password"])
        agents[first_name] = user
    return agents
