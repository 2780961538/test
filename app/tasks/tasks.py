from . import celery_app
from pathlib import Path
from datetime import datetime
from app.config import settings
from app.services import ModelService, LogService
from app.database import Database


@celery_app.task(bind=True, max_retries=3)
def process_image_task(self, file_id: str, user_id: str):
    """process image asynchronously and update database"""
    LogService.info(f"starting task: {self.request.id}, file_id: {file_id}")

    db = Database()
    info = db.get_image(file_id)

    match info and info.get("local_path"):
        case False:
            db.close()
            return {"code": 404, "error": "file not found", "file_id": file_id}

    path = Path(info["local_path"])
    match path.exists():
        case False:
            db.close()
            return {"code": 404, "error": f"file not exists: {path}", "file_id": file_id}

    model = ModelService()
    start = datetime.now()
    result = model.process_image(path, [])
    processing_time = round((datetime.now() - start).total_seconds(), 1)

    processing_result = {
        "converted_text": result["converted_text"],
        "model_used": result["model_used"],
        "processing_time": processing_time,
        "token_consumed": result["token_consumed"],
        "file_id": file_id,
        "user_id": user_id
    }

    db.update_image_processing_result(file_id, processing_result)
    db.conn.commit()
    db.close()

    LogService.info(f"completed task: {self.request.id}, file_id: {file_id}")
    return {"code": 200, "data": processing_result}
