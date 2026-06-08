"""
Celery app initialization - import from config.celery
"""
from config.celery import app as celery_app

__all__ = ('celery_app',)
