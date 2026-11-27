import time
from django.core.management.base import BaseCommand
from django.db import connections
from django.db.utils import OperationalError


class Command(BaseCommand):
    help = "Wait for database to be available"

    def add_arguments(self, parser):
        parser.add_argument(
            "--database",
            default="default",
            help="Database alias to wait for (default: 'default')",
        )
        parser.add_argument(
            "--timeout",
            type=int,
            default=30,
            help="Maximum time to wait in seconds (default: 30)",
        )
        parser.add_argument(
            "--interval",
            type=int,
            default=1,
            help="Interval between connection attempts in seconds (default: 1)",
        )

    def handle(self, *args, **options):
        database = options["database"]
        timeout = options["timeout"]
        interval = options["interval"]

        self.stdout.write(f"Waiting for database '{database}'...")

        start_time = time.time()
        while time.time() - start_time < timeout:
            try:
                connections[database].ensure_connection()
                self.stdout.write(
                    self.style.SUCCESS(f"Database '{database}' is available!")
                )
                return
            except OperationalError:
                self.stdout.write(
                    f"Database unavailable, waiting {interval} second(s)..."
                )
                time.sleep(interval)

        self.stderr.write(
            self.style.ERROR(
                f"Timeout: Database '{database}' not available after {timeout} seconds"
            )
        )
        exit(1)