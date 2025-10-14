#!/usr/bin/env python3
"""Celery Worker启动脚本（修复路径问题）"""

import os
import sys
import platform
from pathlib import Path
from app.tasks import celery_app


def add_project_to_path():
    """将项目根目录添加到Python路径（确保与FastAPI服务路径一致）"""
    current_file_path = Path(__file__).absolute()  # celery_worker.py的绝对路径
    project_root = current_file_path.parent  # 项目根目录（celery_worker.py所在目录）

    # 确保项目根目录在Python路径中，且优先加载
    if project_root not in sys.path:
        sys.path.insert(0, str(project_root))
        print(f"✅ 已添加项目根目录到Python路径：{project_root}")

    # 验证上传目录路径是否正确
    from app.config import settings
    print(f"🔍 Celery Worker 上传目录：{settings.upload_dir}")


def start_worker():
    """启动Celery Worker"""
    print("\n" + "=" * 60)
    print("🚀 Celery Worker启动信息")
    print("=" * 60)
    print(f"🖥️  当前操作系统：{platform.system()}")
    print(f"📌 任务队列：image_tasks")
    print("=" * 60 + "\n")

    # 启动Celery Worker
    celery_app.worker_main([
        'worker',
        '--loglevel=info',
        '--concurrency=4',  # 并发数
        '--pool=gevent' if platform.system() != "Windows" else '--pool=solo'
    ])


def main():
    """主函数：初始化并启动Worker"""
    add_project_to_path()

    try:
        start_worker()
    except KeyboardInterrupt:
        print("\n\n👋 Worker已被手动停止（Ctrl+C）")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ Worker启动失败：{str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    main()
