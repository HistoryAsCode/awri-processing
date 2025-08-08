"""
Celery configuration for asynchronous task processing.

Handles OCR processing, data ingestion, and validation tasks.
"""

import os
from celery import Celery
from celery.schedules import crontab
from kombu import Exchange, Queue
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Redis connection
REDIS_HOST = os.getenv('REDIS_HOST', 'localhost')
REDIS_PORT = os.getenv('REDIS_PORT', '6379')
REDIS_DB = os.getenv('REDIS_DB', '0')
BROKER_URL = f'redis://{REDIS_HOST}:{REDIS_PORT}/{REDIS_DB}'
RESULT_BACKEND = BROKER_URL

# Create Celery app
app = Celery('awri_processing')

# Celery configuration
app.conf.update(
    # Broker settings
    broker_url=BROKER_URL,
    result_backend=RESULT_BACKEND,
    
    # Task settings
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    
    # Task execution settings
    task_track_started=True,
    task_time_limit=3600,  # 1 hour hard limit
    task_soft_time_limit=3300,  # 55 minute soft limit
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=1000,
    
    # Result backend settings
    result_expires=86400,  # Results expire after 1 day
    result_compression='gzip',
    
    # Error handling
    task_reject_on_worker_lost=True,
    task_ignore_result=False,
    
    # Routing
    task_default_queue='default',
    task_default_exchange='default',
    task_default_exchange_type='direct',
    task_default_routing_key='default',
    
    # Define queues
    task_queues=(
        Queue('default', Exchange('default'), routing_key='default'),
        Queue('ocr', Exchange('ocr'), routing_key='ocr.#'),
        Queue('validation', Exchange('validation'), routing_key='validation.#'),
        Queue('ingestion', Exchange('ingestion'), routing_key='ingestion.#'),
        Queue('export', Exchange('export'), routing_key='export.#'),
        Queue('priority', Exchange('priority'), routing_key='priority.#'),
    ),
    
    # Route tasks to specific queues
    task_routes={
        'ingestion.tasks.process_ocr': {'queue': 'ocr'},
        'ingestion.tasks.validate_record': {'queue': 'validation'},
        'ingestion.tasks.ingest_data': {'queue': 'ingestion'},
        'ingestion.tasks.export_data': {'queue': 'export'},
        'ingestion.tasks.priority_task': {'queue': 'priority'},
    },
    
    # Scheduled tasks
    beat_schedule={
        # Process pending OCR queue every 5 minutes
        'process-ocr-queue': {
            'task': 'ingestion.tasks.process_pending_ocr',
            'schedule': crontab(minute='*/5'),
            'options': {'queue': 'ocr'}
        },
        
        # Clean up old processing records daily at 2 AM
        'cleanup-old-records': {
            'task': 'ingestion.tasks.cleanup_old_records',
            'schedule': crontab(hour=2, minute=0),
            'options': {'queue': 'default'}
        },
        
        # Generate daily statistics at 3 AM
        'generate-daily-stats': {
            'task': 'ingestion.tasks.generate_statistics',
            'schedule': crontab(hour=3, minute=0),
            'options': {'queue': 'default'}
        },
        
        # Database backup at 4 AM
        'database-backup': {
            'task': 'ingestion.tasks.backup_database',
            'schedule': crontab(hour=4, minute=0),
            'options': {'queue': 'priority'}
        },
        
        # Check for failed tasks every hour
        'retry-failed-tasks': {
            'task': 'ingestion.tasks.retry_failed_tasks',
            'schedule': crontab(minute=0),
            'options': {'queue': 'default'}
        },
    },
    
    # Monitoring
    worker_send_task_events=True,
    task_send_sent_event=True,
    
    # Concurrency
    worker_concurrency=int(os.getenv('WORKER_CONCURRENCY', '4')),
    
    # Logging
    worker_hijack_root_logger=False,
    worker_log_color=True,
    worker_log_format='[%(asctime)s: %(levelname)s/%(processName)s] %(message)s',
    worker_task_log_format='[%(asctime)s: %(levelname)s/%(processName)s][%(task_name)s(%(task_id)s)] %(message)s',
)

# Import tasks to register them
app.autodiscover_tasks(['ingestion'])