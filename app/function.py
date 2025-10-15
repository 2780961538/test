from fastapi import File, UploadFile, Form, Query
from typing import List
from pathlib import Path
import uuid
import asyncio
from .database import Database
from .services import ModelService
from .config import settings
from .async_utils import AsyncTaskManager
from celery.result import AsyncResult
from .tasks import process_image_task

async_manager = AsyncTaskManager(max_concurrent=3)

def parse_list_param(param: List[str]) -> List[str]:
    """解析列表参数（支持逗号分隔格式）"""
    parsed = []
    for item in param:
        parsed.extend(item.split(","))
    return [p.strip() for p in parsed if p.strip()]

async def upload_multiple_images(
        files: List[UploadFile],
        user_id: str
):
    """上传多个文件"""
    allowed_mime = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
                    ".webp": "image/webp", ".bmp": "image/bmp", ".wav": "audio/wav", ".mp3": "audio/mpeg"}.values()
    success, fail = [], []
    db = Database()

    for file in files:
        match file.content_type in allowed_mime:
            case False:
                fail.append({"filename": file.filename, "reason": f"不支持的类型: {file.content_type}"})
                continue

        ext = file.filename.split(".")[-1].lower()
        file_id = f"img_{uuid.uuid4().hex[:12]}"
        path = settings.upload_dir / f"{file_id}.{ext}"
        url = f"{settings.base_url}/static/images/{file_id}.{ext}"

        with open(path, "wb") as f:
            f.write(await file.read())

        db.insert_image(ext, file_id, url, str(path), user_id)
        success.append({"filename": file.filename, "file_id": file_id, "file_url": url})

    db.conn.commit()
    db.close()
    return {"code": 200, "data": {"success": success, "fail": fail}}

async def process_multiple_async_concurrent(
        file_ids: List[str],
        user_id: str
):
    """异步并发处理多个图像"""
    db = Database()
    model_service = ModelService()
    parsed_file_ids = parse_list_param(file_ids)

    async def process_single(file_id: str) -> dict:
        """异步处理单个文件"""
        info = db.get_image(file_id.strip())
        match info:
            case _ if not info:
                return {"file_id": file_id, "error": "文件未找到"}
            case _ if not info.get("local_path"):
                return {"file_id": file_id, "error": "缺少本地路径"}

        path = Path(info["local_path"])
        match path.exists():
            case False:
                return {"file_id": file_id, "error": f"文件不存在: {path}"}

        result = await model_service.process_image_async(path, [])
        return {**result, "file_id": file_id}

    task_results = await asyncio.wait_for(
        async_manager.run_tasks(
            tasks=[process_single] * len(parsed_file_ids),
            args_list=[[fid] for fid in parsed_file_ids]
        ),
        timeout=300
    )

    for res in task_results:
        if "error" not in res:
            db.update_image_processing_result(res["file_id"], res)

    db.conn.commit()
    db.close()
    return {
        "code": 200,
        "message": f"并发处理了 {len(task_results)} 个文件",
        "data": {"results": task_results}
    }

async def get_batch_image_info(
        file_ids: List[str]
):
    """批量获取多个文件信息"""
    db = Database()
    results = []
    parsed_file_ids = parse_list_param(file_ids)

    for file_id in parsed_file_ids:
        info = db.get_image(file_id.strip())
        match info:
            case _ if info:
                results.append(info)
            case _:
                results.append({"file_id": file_id, "error": "文件未找到"})

    db.close()
    return {
        "code": 200,
        "message": f"获取了 {len(results)} 个文件信息",
        "data": {"files": results}
    }

async def get_multiple_tasks(
        task_ids: List[str]
):
    """通过任务ID获取多个任务状态"""
    parsed_task_ids = parse_list_param(task_ids)

    async def query_task(task_id: str) -> dict:
        """查询单个任务状态"""
        task = AsyncResult(task_id, app=process_image_task.app)
        file_id = task.result.get("file_id") if task.status == "SUCCESS" and isinstance(task.result, dict) else None
        return {
            "task_id": task_id,
            "status": task.status,
            "result": task.result if task.status == "SUCCESS" else None,
            "error": str(task.result) if task.status == "FAILURE" else None,
            "file_id": file_id
        }

    tasks = [query_task] * len(parsed_task_ids)
    args_list = [[tid] for tid in parsed_task_ids]
    task_results = await async_manager.run_tasks(tasks=tasks, args_list=args_list)

    return {
        "code": 200,
        "message": f"获取了 {len(task_results)} 个任务状态",
        "data": {"tasks": task_results}
    }