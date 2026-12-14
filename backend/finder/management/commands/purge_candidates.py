from django.core.management.base import BaseCommand, CommandError
from finder.models import Candidate, Job


class Command(BaseCommand):
    help = "Delete stored candidate data for a specific job or across all jobs."

    def add_arguments(self, parser):
        parser.add_argument("--job-id", type=int, help="Delete candidates for a specific Job ID.")
        parser.add_argument("--all", action="store_true", help="Delete all stored candidates.")

    def handle(self, *args, **options):
        job_id = options.get("job_id")
        delete_all = options.get("all")

        if not job_id and not delete_all:
            raise CommandError("Specify either --job-id <id> or --all.")

        if job_id is not None:
            if not Job.objects.filter(pk=job_id).exists():
                raise CommandError(f"Job #{job_id} does not exist.")
            deleted, _ = Candidate.objects.filter(job_id=job_id).delete()
            self.stdout.write(self.style.SUCCESS(f"Deleted {deleted} candidate(s) for Job #{job_id}."))
            return

        deleted, _ = Candidate.objects.all().delete()
        self.stdout.write(self.style.SUCCESS(f"Deleted {deleted} candidate(s) across all jobs."))
