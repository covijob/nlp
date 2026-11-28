import os
import sys

from django.apps import AppConfig


class PaieskaConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "paieska"

    def ready(self):
        serveris = "runserver" in sys.argv
        vaikinis_procesas = os.environ.get("RUN_MAIN") == "true" or "--noreload" in sys.argv
        if serveris and vaikinis_procesas:
            from . import paslauga

            paslauga.pakrauti_fone()
