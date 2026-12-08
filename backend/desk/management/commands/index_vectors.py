from django.core.management.base import BaseCommand

from desk import vectorstore


class Command(BaseCommand):
    help = "Embed KB articles + resolved tickets into Qdrant."

    def add_arguments(self, parser):
        parser.add_argument("--recreate", action="store_true",
                            help="Drop and rebuild both collections.")

    def handle(self, *args, **options):
        counts = vectorstore.index_all(recreate=options["recreate"])
        self.stdout.write(self.style.SUCCESS(
            f"Indexed into Qdrant: {counts[vectorstore.KB_COLLECTION]} articles, "
            f"{counts[vectorstore.TICKET_COLLECTION]} resolved tickets."))
