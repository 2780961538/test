from fastapi import APIRouter, File, UploadFile, Form, Query, Body
from typing import List, Dict
from .config import settings
from .function import upload_multiple_images, process_multiple_async_concurrent, get_batch_image_info, get_multiple_tasks
from .msg_clean import clean_msg

router = APIRouter(prefix=settings.api_v1_prefix)

@router.post("/image_audio/upload-multiple")
async def upload_multiple_images_route(
        files: List[UploadFile] = File(...),
        user_id: str = Form(default="test_user_001")
):
    """上传多个文件"""
    return await upload_multiple_images(files, user_id)

@router.post("/image_audio/process-multiple-async")
async def process_multiple_async_concurrent_route(
        file_ids: List[str] = Form(..., alias="file_ids"),
        user_id: str = Form(default="test_user_001")
):
    """异步并发处理多个图像"""
    return await process_multiple_async_concurrent(file_ids, user_id)

@router.get("/image_audio/batch")
async def get_batch_image_info_route(
        file_ids: List[str] = Query(..., alias="file_ids")
):
    """批量获取多个文件信息"""
    return await get_batch_image_info(file_ids)

@router.get("/image_audio/task-multiple")
async def get_multiple_tasks_route(
        task_ids: List[str] = Query(..., alias="task_ids")
):
    """获取多个任务的状态"""
    return await get_multiple_tasks(task_ids)

@router.post("/message/clean")
async def clean_messages_route(
        messages: List[Dict] = Body(...)
):
    """清洗消息列表，处理文本和非文本内容"""
    return await clean_msg(messages)