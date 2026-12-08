# Phase 3: assignees become real Django users.
# Old free-text names ("Sushil", "Meera") are mapped to the seeded demo
# agent accounts (see desk/agents.py; demo password documented in README).

import django.db.models.deletion
from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.db import migrations, models

DEMO_AGENTS = [
    ("sushil", "Sushil", "sushil@resolvedesk.example"),
    ("meera", "Meera", "meera@resolvedesk.example"),
]
DEMO_PASSWORD = "resolvedesk-demo"  # public demo credential, README-documented


def map_assignees(apps, schema_editor):
    User = apps.get_model(settings.AUTH_USER_MODEL.split(".")[0],
                          settings.AUTH_USER_MODEL.split(".")[1])
    Ticket = apps.get_model("desk", "Ticket")
    by_first_name = {}
    for username, first_name, email in DEMO_AGENTS:
        user, created = User.objects.get_or_create(
            username=username,
            defaults={"first_name": first_name, "email": email,
                      "password": make_password(DEMO_PASSWORD)})
        by_first_name[first_name] = user
    for ticket in Ticket.objects.exclude(assignee=""):
        user = by_first_name.get(ticket.assignee)
        if user is not None:
            ticket.assignee_user = user
            ticket.save(update_fields=["assignee_user"])


class Migration(migrations.Migration):

    dependencies = [
        ('desk', '0002_evalrun_evalresult'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name='ticket',
            name='assignee_user',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='assigned_tickets', to=settings.AUTH_USER_MODEL),
        ),
        migrations.RunPython(map_assignees, migrations.RunPython.noop),
        migrations.RemoveField(model_name='ticket', name='assignee'),
        migrations.RenameField(model_name='ticket', old_name='assignee_user', new_name='assignee'),
    ]
