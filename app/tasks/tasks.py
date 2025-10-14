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


@celery_app.task(bind=True, max_retries=3)
def process_image_task(self, file_id: str, user_id: str):
    """异步任务：处理图片并更新数据库（修复路径查找问题）"""
    LogService.info(f"开始执行异步任务：task_id={self.request.id}，file_id={file_id}")

    try:
        # 1. 从数据库获取图片本地路径
        db = Database()
        image_info = db.get_image(file_id)
        db.close()

        if not image_info:
            error_msg = f"图片记录不存在（file_id={file_id}）"
            LogService.error(error_msg)
            return {"code": 404, "message": error_msg, "data": None, "file_id": file_id, "user_id": user_id}

        # 2. 验证本地路径存在性
        local_path = Path(image_info.get("local_path")).absolute()
        LogService.info(f"数据库返回的路径：{image_info.get('local_path')}")
        LogService.info(f"上传目录：{settings.upload_dir}")
        if not local_path or not local_path.exists():
            error_msg = f"图片文件不存在（file_id={file_id}，路径：{local_path}）"
            if settings.upload_dir.exists():
                existing_files = [f.name for f in settings.upload_dir.glob("*")]
                LogService.error(f"目录下的文件：{existing_files}")
            LogService.error(error_msg)
            return {"code": 404, "message": error_msg, "data": None, "file_id": file_id, "user_id": user_id}

        LogService.info(f"找到图片文件：路径={local_path} | file_id={file_id}")

        # 3. 调用模型服务处理图片
        model_service = ModelService()
        start_time = datetime.now()
        model_result = model_service.process_image(local_path, chat_history=[])
        processing_time = round((datetime.now() - start_time).total_seconds(), 1)

        # 4. 组装处理结果（与同步接口格式一致）
        processing_result = {
            "converted_text": model_result["converted_text"],
            "model_used": model_result["model_used"],
            "processing_time": processing_time,
            "token_consumed": model_result["token_consumed"],
            "file_id": file_id,
            "user_id": user_id
        }

        # 5. 更新数据库处理结果
        db = Database()
        db.update_image_processing_result(file_id, processing_result)
        db.close()

        # 6. 返回处理结果
        LogService.info(f"异步任务执行成功：task_id={self.request.id}，file_id={file_id}")

        return {"code": 200, "message": "图片异步处理成功", "data": processing_result}
    except Exception as e:
        error_msg = f"异步任务执行失败：task_id={self.request.id}，file_id={file_id} | 错误信息={str(e)}"
        LogService.error(error_msg)
        return {"code": 500, "message": error_msg, "data": None, "file_id": file_id, "user_id": user_id}