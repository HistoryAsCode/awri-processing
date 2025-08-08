"""
Celery worker for processing tasks.
"""

import os
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from celery import Celery
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Import Celery app
from ingestion.celery_config import app

if __name__ == '__main__':
    # Start worker
    app.start()