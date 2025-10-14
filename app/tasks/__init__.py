from celery import Celery
from pathlib import Path
from datetime import datetime
from app.config import settings
from app.services import ModelService, LogService
from app.database import Database

# 初始化 Celery 实例（使用配置文件中的 Redis 远程地址+密码）
celery_app = Celery(
    "image_tasks",
    # 格式：redis://:密码@主机:端口/数据库编号
    broker=f"redis://:{settings.redis_password}@{settings.redis_host}:{settings.redis_port}/{settings.redis_db}",
    backend=f"redis://:{settings.redis_password}@{settings.redis_host}:{settings.redis_port}/{settings.redis_db}",
    broker_connection_retry_on_startup=True  # 启动时自动重试连接 Redis
)

# 配置任务结果过期时间（1小时，避免 Redis 存储过多历史数据）
celery_app.conf.result_expires = 3600  # 单位：秒


@celery_app.task(bind=True, max_retries=3)  # 绑定任务+失败自动重试3次
def process_image_task(self, file_id: str, user_id: str):
    """异步任务：处理图片并更新数据库"""
    LogService.info(f"开始执行异步任务：task_id={self.request.id}，file_id={file_id}")

    # 1. 查找本地图片文件（从 uploads 目录根据 file_id 匹配）
    image_files = list(settings.upload_dir.glob(f"{file_id}.*"))
    has_image = bool(image_files)

    if not has_image:
        return {
            "error": f"图片文件不存在（file_id={file_id}）",
            "file_id": file_id,
            "user_id": user_id
        }

    image_path = image_files[0]

    # 2. 调用模型服务处理图片
    model_service = ModelService()
    start_time = datetime.now()
    model_result = model_service.process_image(image_path, chat_history=[])
    processing_time = round((datetime.now() - start_time).total_seconds(), 1)

    # 3. 组装处理结果（与同步接口格式一致）
    processing_result = {
        "converted_text": model_result["converted_text"],
        "model_used": model_result["model_used"],
        "processing_time": processing_time,
        "token_consumed": model_result["token_consumed"],
        "file_id": file_id,
        "user_id": user_id
    }

    # 4. 更新数据库处理结果
    db = Database()
    db.update_image_processing_result(file_id, processing_result)
    db.close()

    # 5. 返回处理结果（将存入 Redis，供查询接口读取）
    LogService.info(f"异步任务执行成功：task_id={self.request.id}，file_id={file_id}")
    return processing_result
