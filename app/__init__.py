from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from .routes import router as image_router
from .services import LogService
from .config import settings


def create_app() -> FastAPI:
    """create and configure fastapi application"""
    app = FastAPI(
        title="image processing api",
        version="1.1.0",
        description="supports synchronous and asynchronous image processing"
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    static_dir = Path(__file__).parent / "static" / "images"
    static_dir.mkdir(exist_ok=True, parents=True)
    app.mount("/static/images", StaticFiles(directory=static_dir), name="static_images")

    app.include_router(router=image_router, tags=["image"])

    @app.get("/", tags=["system"])
    def health_check():
        """health check endpoint"""
        return {
            "status": "healthy",
            "version": "1.1.0",
            "docs_url": f"http://{settings.host}:{settings.port}/docs"
        }

    @app.on_event("startup")
    def startup():
        """run on application startup"""
        LogService.init_logger()
        LogService.info(f"service started at http://{settings.host}:{settings.port}")

    return app


app = create_app()
