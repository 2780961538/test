import sys
import platform
import uvicorn
from pathlib import Path
from app.config import settings


def add_project_path():
    """add project root to python path"""
    root = Path(__file__).parent
    if root not in sys.path:
        sys.path.append(str(root))
        print(f"added project root: {root}")


def start_server():
    """start uvicorn server"""
    workers = 1 if platform.system() == "Windows" else (1 if settings.debug else 4)
    print(f"starting server on http://{settings.host}:{settings.port} with {workers} workers")

    uvicorn.run(
        "app:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
        workers=workers,
        log_level="info"
    )


if __name__ == "__main__":
    add_project_path()
    start_server()
