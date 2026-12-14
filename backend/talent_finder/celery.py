import os
from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "talent_finder.settings")

app = Celery("talent_finder")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
