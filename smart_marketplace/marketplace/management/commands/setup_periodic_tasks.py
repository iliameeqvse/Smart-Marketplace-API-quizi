"""
Management command to set up the Celery Beat periodic schedule for daily statistics.
Run once after migrations: python manage.py setup_periodic_tasks
"""
from django.core.management.base import BaseCommand
from django_celery_beat.models import PeriodicTask, CrontabSchedule
import json


class Command(BaseCommand):
    help = 'Set up periodic Celery Beat tasks'

    def handle(self, *args, **kwargs):
        # Daily at midnight UTC
        schedule, _ = CrontabSchedule.objects.get_or_create(
            minute='0',
            hour='0',
            day_of_week='*',
            day_of_month='*',
            month_of_year='*',
        )

        task, created = PeriodicTask.objects.update_or_create(
            name='Compute Daily Statistics',
            defaults={
                'task': 'marketplace.tasks.compute_daily_statistics',
                'crontab': schedule,
                'args': json.dumps([]),
                'enabled': True,
            }
        )

        action = 'Created' if created else 'Updated'
        self.stdout.write(self.style.SUCCESS(f'{action} periodic task: {task.name}'))
