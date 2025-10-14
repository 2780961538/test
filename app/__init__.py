from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from .routes import router as image_router
from .services import LogService
from .config import settings


def create_app() -> FastAPI:
    """创建并配置FastAPI应用实例"""
    # 1. 初始化FastAPI应用
    app = FastAPI(
        title="图片处理API（优化版）",
        version="1.1.0",
        description="支持同步/异步处理、静态图片访问、日志持久化",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json"
    )

    # 2. 配置CORS（支持跨域请求）
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # 生产环境建议指定具体域名
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 3. 挂载静态图片目录（支持浏览器访问）
    static_images_dir = Path(__file__).parent / "static" / "images"
    static_images_dir.mkdir(exist_ok=True, parents=True)  # 自动创建目录
    app.mount(
        "/static/images",  # URL路径（对应file_url）
        StaticFiles(directory=static_images_dir),  # 本地目录
        name="static_images"  # 别名（可选）
    )

    # 4. 注册路由
    app.include_router(
        router=image_router,
        tags=["image"]
    )

    # 5. 打印已注册路由（便于调试）
    print("✅ 已注册路由列表：")
    [print(f"   - {route.methods} {route.path}")
     for route in app.routes
     if hasattr(route, "path") and hasattr(route, "methods")]

    # 6. 健康检查接口
    @app.get("/", tags=["system"])
    def root_health_check():
        return {
            "status": "healthy",
            "version": "1.1.0",
            "api_prefix": settings.api_v1_prefix,
            "static_url": f"{settings.base_url}/static/images",
            "docs_url": f"http://{settings.host}:{settings.port}/docs"
        }

    # 7. 启动事件（初始化日志）
    @app.on_event("startup")
    def startup_event():
        LogService.init_logger()  # 初始化文件日志
        LogService.info(f"✅ 服务启动成功！地址：http://{settings.host}:{settings.port}")

    return app


# 暴露应用实例
app = create_app()


# 本地测试入口
if __name__ == "__main__":
    import uvicorn
    print(f"\n🚀 本地测试模式启动...")
    print(f"服务地址：http://{settings.host}:{settings.port}")
    uvicorn.run(
        app="app:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
        log_level="info"
    )
