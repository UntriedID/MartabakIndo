import os
import shutil
import subprocess

from django.conf import settings
from django.contrib.staticfiles.management.commands.runserver import (
    Command as StaticFilesRunserver,
)
from django.core.management.base import CommandError
from django.utils.autoreload import DJANGO_AUTORELOAD_ENV


class Command(StaticFilesRunserver):
    help = "Builds the frontend and starts Django's development server."

    def run(self, **options):
        # Build in the parent so Django's Python reloader can restart freely.
        is_reload_child = (
            options["use_reloader"] and os.environ.get(DJANGO_AUTORELOAD_ENV) == "true"
        )
        if not is_reload_child:
            self.build_frontend()
        super().run(**options)

    def build_frontend(self):
        npm = shutil.which("npm")
        if npm is None:
            raise CommandError("npm is required to build the frontend. Install Node.js and npm.")

        self.stdout.write("Building frontend assets...")
        self.stdout.flush()
        try:
            subprocess.run([npm, "run", "build"], cwd=settings.BASE_DIR, check=True)
        except subprocess.CalledProcessError as exc:
            raise CommandError(
                "Frontend build failed. Run 'npm ci' to install the locked dependencies "
                "and check the build output above."
            ) from exc
        except OSError as exc:
            raise CommandError(f"Could not start npm: {exc}") from exc
