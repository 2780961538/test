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
    print(f"调试: 进入 parse_list_param, 输入参数: {param}")
    parsed = []
    for item in param:
        parsed.extend(item.split(","))
    parsed = [p.strip() for p in parsed if p.strip()]
    print(f"调试: parse_list_param 解析结果: {parsed}")
    return parsed


async def upload_multiple_images(
        files: List[UploadFile],
        user_id: str
):
    """上传多个文件"""
    print(f"调试: 进入 upload_multiple_images, 用户ID: {user_id}, 文件数量: {len(files)}")
    allowed_mime = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
                    ".webp": "image/webp", ".bmp": "image/bmp", ".wav": "audio/wav", ".mp3": "audio/mpeg"}.values()
    success, fail = [], []
    db = Database()
    print("调试: 数据库连接已初始化")

    for file in files:
        print(f"调试: 处理文件: {file.filename}, 类型: {file.content_type}")
        match file.content_type in allowed_mime:
            case False:
                fail.append({"filename": file.filename, "reason": f"不支持的类型: {file.content_type}"})
                print(f"调试: 文件 {file.filename} 类型不支持")
                continue

        ext = file.filename.split(".")[-1].lower()
        file_id = f"img_{uuid.uuid4().hex[:12]}"
        path = settings.upload_dir / f"{file_id}.{ext}"
        url = f"{settings.base_url}/static/images/{file_id}.{ext}"
        print(f"调试: 生成文件ID: {file_id}, 保存路径: {path}, URL: {url}")

        with open(path, "wb") as f:
            f.write(await file.read())
        print(f"调试: 文件 {file.filename} 已保存到 {path}")

        db.insert_image(ext, file_id, url, str(path), user_id)
        success.append({"filename": file.filename, "file_id": file_id, "file_url": url})
        print(f"调试: 文件 {file.filename} 已记录到数据库")

    db.conn.commit()
    db.close()
    print("调试: 数据库事务已提交并关闭")
    return {"code": 200, "data": {"success": success, "fail": fail}}


async def process_multiple_async_concurrent(
        file_ids: List[str],
        user_id: str
):
    """异步并发处理多个图像"""
    print(f"调试: 进入 process_multiple_async_concurrent, 用户ID: {user_id}, 文件ID列表: {file_ids}")
    db = Database()
    model_service = ModelService()
    parsed_file_ids = parse_list_param(file_ids)
    print(f"调试: 解析后的文件ID列表: {parsed_file_ids}")

    async def process_single(file_id: str) -> dict:
        """异步处理单个文件"""
        print(f"调试: 处理单个文件, 文件ID: {file_id}")
        info = db.get_image(file_id.strip())
        match info:
            case _ if not info:
                print(f"调试: 文件ID {file_id} 在数据库中未找到")
                return {"file_id": file_id, "error": "文件未找到"}
            case _ if not info.get("local_path"):
                print(f"调试: 文件ID {file_id} 缺少本地路径")
                return {"file_id": file_id, "error": "缺少本地路径"}

        path = Path(info["local_path"])
        print(f"调试: 文件 {file_id} 的本地路径: {path}")
        match path.exists():
            case False:
                print(f"调试: 文件 {path} 不存在")
                return {"file_id": file_id, "error": f"文件不存在: {path}"}

        result = await model_service.process_image_async(path, [])
        print(f"调试: 文件 {file_id} 处理结果: {result}")
        return {**result, "file_id": file_id}

    task_results = await asyncio.wait_for(
        async_manager.run_tasks(
            tasks=[process_single] * len(parsed_file_ids),
            args_list=[[fid] for fid in parsed_file_ids]
        ),
        timeout=300
    )
    print(f"调试: 并发处理完成, 结果数量: {len(task_results)}")

    for res in task_results:
        if "error" not in res:
            db.update_image_processing_result(res["file_id"], res)
            print(f"调试: 更新文件 {res['file_id']} 的处理结果到数据库")

    db.conn.commit()
    db.close()
    print("调试: 数据库事务已提交并关闭")
    return {
        "code": 200,
        "message": f"并发处理了 {len(task_results)} 个文件",
        "data": {"results": task_results}
    }


async def get_batch_image_info(
        file_ids: List[str]
):
    """批量获取多个文件信息"""
    print(f"调试: 进入 get_batch_image_info, 文件ID列表: {file_ids}")
    db = Database()
    results = []
    parsed_file_ids = parse_list_param(file_ids)
    print(f"调试: 解析后的文件ID列表: {parsed_file_ids}")

    for file_id in parsed_file_ids:
        info = db.get_image(file_id.strip())
        print(f"调试: 查询文件ID {file_id}, 结果: {info}")
        match info:
            case _ if info:
                results.append(info)
            case _:
                results.append({"file_id": file_id, "error": "文件未找到"})

    db.close()
    print("调试: 数据库已关闭")
    return {
        "code": 200,
        "message": f"获取了 {len(results)} 个文件信息",
        "data": {"files": results}
    }


async def get_multiple_tasks(
        task_ids: List[str]
):
    """通过任务ID获取多个任务状态"""
    print(f"调试: 进入 get_multiple_tasks, 任务ID列表: {task_ids}")
    parsed_task_ids = parse_list_param(task_ids)
    print(f"调试: 解析后的任务ID列表: {parsed_task_ids}")

    async def query_task(task_id: str) -> dict:
        """查询单个任务状态"""
        print(f"调试: 查询任务ID: {task_id}")
        task = AsyncResult(task_id, app=process_image_task.app)
        file_id = task.result.get("file_id") if task.status == "SUCCESS" and isinstance(task.result, dict) else None
        result = {
            "task_id": task_id,
            "status": task.status,
            "result": task.result if task.status == "SUCCESS" else None,
            "error": str(task.result) if task.status == "FAILURE" else None,
            "file_id": file_id
        }
        print(f"调试: 任务 {task_id} 查询结果: {result}")
        return result

    tasks = [query_task] * len(parsed_task_ids)
    args_list = [[tid] for tid in parsed_task_ids]
    task_results = await async_manager.run_tasks(tasks=tasks, args_list=args_list)
    print(f"调试: 任务状态查询完成, 结果数量: {len(task_results)}")

    return {
        "code": 200,
        "message": f"获取了 {len(task_results)} 个任务状态",
        "data": {"tasks": task_results}
    }
