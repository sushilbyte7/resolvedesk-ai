from django.core.management.base import BaseCommand

from desk import evaluation


class Command(BaseCommand):
    help = "Run the AI-quality evaluation (RAGAS-style metrics, local)."

    def handle(self, *args, **options):
        run = evaluation.run_evaluation()
        self.stdout.write(self.style.SUCCESS(
            f"Eval run #{run.id} via {run.retriever}: {run.metrics}"))
