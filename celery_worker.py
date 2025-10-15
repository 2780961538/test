import sys
import platform
from pathlib import Path
from app.tasks import celery_app, process_image_task


def add_project_path():
    """add project root to python path"""
    root = Path(__file__).parent
    if root not in sys.path:
        sys.path.insert(0, str(root))
        print(f"added project root: {root}")

    from app.config import settings
    print(f"upload directory: {settings.upload_dir}")


def start_worker():
    """start celery worker"""
    print(f"starting celery worker for queue: image_tasks")
    celery_app.worker_main([
        'worker',
        '--loglevel=info',
        '--concurrency=4',
        '--pool=gevent' if platform.system() != "Windows" else '--pool=solo'
    ])


if __name__ == "__main__":
    add_project_path()
    start_worker()
