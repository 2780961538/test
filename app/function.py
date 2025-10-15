from fastapi import File, UploadFile, Form, Query, Body
from typing import List
from pathlib import Path
import uuid
import asyncio
import aiohttp
from app.database import Database
from app.services import ModelService
from app.config import settings
from app.async_utils import AsyncTaskManager
from celery.result import AsyncResult
from app.tasks import process_image_task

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


async def clean_messages(
        messages: List[dict]
):
    """清洗消息列表，根据类型处理内容"""
    msg_clear = []
    model_service = ModelService()
    temp_dir = settings.upload_dir / "temp"
    temp_dir.mkdir(parents=True, exist_ok=True)  # 确保临时目录存在

    async def download_file(url: str) -> Path:
        """异步下载文件到临时目录"""
        ext = url.split(".")[-1].lower()
        file_id = f"temp_{uuid.uuid4().hex[:12]}"
        local_path = temp_dir / f"{file_id}.{ext}"
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                content = await response.read()
                with open(local_path, "wb") as f:
                    f.write(content)
        return local_path

    async def process_message(msg: dict) -> dict:
        """异步处理单条消息"""
        role = msg.get("role", "")
        content = msg.get("content", "")
        msg_type = msg.get("type", "text") or "text"  # 将空字符串视为 "text"

        match msg_type:
            case "text":
                return {"role": role, "content": content}
            case "not_text":
                # 判断是否为 URL
                is_url = content.startswith("http://") or content.startswith("https://")
                path = None
                match is_url:
                    case True:
                        path = await download_file(content)
                    case False:
                        path = Path(content)

                match path.exists():
                    case False:
                        return {"role": role, "content": f"文件不存在: {content}"}

                result = await model_service.process_image_async(path, [])
                content_txt = result.get("text", f"处理失败: {content}")

                # 如果是下载的文件，处理后删除
                match is_url:
                    case True:
                        path.unlink(missing_ok=True)

                return {"role": role, "content": content_txt}
            case _:
                return {"role": role, "content": f"未知类型: {msg_type}"}

    tasks = [process_message] * len(messages)
    args_list = [[msg] for msg in messages]
    cleaned_messages = await async_manager.run_tasks(tasks=tasks, args_list=args_list)

    msg_clear.extend(cleaned_messages)
    return {
        "code": 200,
        "message": f"清洗了 {len(msg_clear)} 条消息",
        "data": {"msg_clear": msg_clear}
    }


if __name__ == "__main__":
    """测试 clean_messages 函数"""
    test_messages = [
        {"role": "user", "content": "你好", "type": "text"},
        {"role": "user", "content": "./test1.jpg", "type": "not_text"}
    ]
    result = asyncio.run(clean_messages(test_messages))
    print(result)