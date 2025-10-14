#!/usr/bin/env python3
"""项目启动入口（适配多系统）"""

import sys
import platform
import uvicorn
from pathlib import Path
from app.config import settings  # 从app.config导入配置


def add_project_to_path():
    """将项目根目录添加到Python路径（确保导入正常）"""
    current_file_path = Path(__file__).absolute()
    project_root = current_file_path.parent  # 根目录：module-10-image-port/
    if project_root not in sys.path:
        sys.path.append(str(project_root))
        print(f"✅ 已添加项目根目录到Python路径：{project_root}")


def start_server():
    """启动UVicorn服务器"""
    print("\n" + "=" * 60)
    print("🚀 图片处理API服务启动信息")
    print("=" * 60)
    print(f"🖥️  当前操作系统：{platform.system()}")
    print(f"📌 服务访问地址：http://{settings.host}:{settings.port}")
    print(f"📚 API文档地址：http://{settings.host}:{settings.port}/docs")

    # 确定进程数（Windows单进程）
    workers = 1 if platform.system() == "Windows" else (1 if settings.debug else 4)
    print(f"🔧 服务进程数：{workers}（Windows系统不支持多进程端口共享）")
    print(f"🔗 使用模型：{settings.vision_model}")
    print(f"📦 图片上传目录：{settings.upload_dir}")
    print("=" * 60 + "\n")

    # 启动服务器
    uvicorn.run(
        app="app:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
        workers=workers,
        log_level="info",
        backlog=100
    )


def main():
    """主函数：初始化并启动服务"""
    add_project_to_path()
    start_server()


if __name__ == "__main__":
    main()
