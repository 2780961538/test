from pathlib import Path
from fastapi import APIRouter, File, UploadFile, Form
from fastapi.responses import JSONResponse
from datetime import datetime
import uuid

# 导入项目内部模块
from .database import Database
from .services import LogService, ModelService
from .config import settings
# 导入 Celery 相关依赖（用于异步任务查询）
from .tasks import celery_app
from celery.result import AsyncResult

# 初始化路由（前缀从 config 读取，保持配置统一）
router = APIRouter(prefix=settings.api_v1_prefix)


@router.post("/image/upload")
async def upload_image(
        file: UploadFile = File(...),
        user_id: str = Form(default="test_user_001")
):
    """图片上传接口：验证格式 → 保存文件 → 插入数据库（含本地路径）→ 返回结果"""
    # 1. 验证图片格式（基于 config 中配置的支持格式，避免硬编码）
    allowed_mime_types = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
        ".bmp": "image/bmp",
        ".wav": "audio/wav",
        ".mp3": "audio/mpeg"
    }.values()

    is_allowed = file.content_type in allowed_mime_types
    if not is_allowed:
        return JSONResponse(
            status_code=400,
            content={
                "code": 400,
                "message": f"不支持的图片格式：{file.content_type}\n仅支持格式：{list(allowed_mime_types)}",
                "data": None
            }
        )

    # 2. 生成唯一文件信息（避免文件名冲突）
    file_ext = file.filename.split(".")[-1].lower()  # 提取文件后缀（小写统一）
    file_id = f"img_{uuid.uuid4().hex[:12]}"  # 生成12位短UUID作为file_id
    file_path = settings.upload_dir / f"{file_id}.{file_ext}"  # 本地保存路径
    file_url = f"{settings.base_url}/static/images/{file_id}.{file_ext}"  # 对外访问URL

    # 3. 保存图片文件（异步读取上传文件）
    with open(file_path, "wb") as f:
        f.write(await file.read())
    LogService.info(f"图片保存成功：file_id={file_id} | 本地路径={file_path} | 访问URL={file_url}")

    # 4. 插入数据库记录（包含本地路径）
    db = Database()
    db.insert_image(
        file_type=file_ext,
        file_id=file_id,
        file_url=file_url,
        local_path=str(file_path),  # 新增：存储本地绝对路径
        user_id=user_id
    )
    db.close()  # 确保数据库连接关闭，避免泄漏

    # 5. 返回标准成功响应
    return JSONResponse({
        "code": 200,
        "message": "图片上传成功",
        "data": {
            "file_id": file_id,
            "file_url": file_url,
            "file_ext": file_ext,
            "local_path": str(file_path),  # 新增：返回本地路径便于调试
            "upload_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "tip": "可调用 /image/process 同步处理或 /image/process-async 异步处理"
        }
    })


@router.get("/image/{file_id}")
async def get_image_info(file_id: str):
    """图片信息查询接口：根据file_id查询上传状态、处理结果等"""
    # 1. 初始化数据库连接
    try:
        db = Database()
    except Exception as e:
        return JSONResponse({
            "code": 500,
            "message": f"数据库连接失败：{str(e)}",
            "data": None
        })

    # 2. 查询图片信息（带表结构校验）
    image_info = db.get_image(file_id)
    db.close()  # 确保连接关闭

    # 处理查询结果
    match image_info:
        case None:
            return JSONResponse({
                "code": 404,
                "message": f"图片不存在（file_id={file_id}）",
                "data": None
            })
        case _:
            # 补充处理状态说明
            image_info["processing_status"] = "已处理" if image_info["converted_text"] else "未处理"
            return JSONResponse({
                "code": 200,
                "message": "图片信息查询成功",
                "data": image_info
            })


@router.post("/image/process")
async def process_image_sync(
        file_id: str = Form(...),
        user_id: str = Form(default="test_user_001")
):
    """图片同步处理接口：阻塞等待处理结果（适合小图片/低并发）"""
    # 1. 从数据库获取图片路径
    db = Database()
    image_info = db.get_image(file_id)
    db.close()

    if not image_info or not image_info.get("local_path"):
        return JSONResponse(
            status_code=404,
            content={
                "code": 404,
                "message": f"图片不存在或路径信息缺失（file_id={file_id}）",
                "data": None
            }
        )

    image_path = Path(image_info["local_path"])
    if not image_path.exists():
        return JSONResponse(
            status_code=404,
            content={
                "code": 404,
                "message": f"图片文件不存在（路径：{image_path}）",
                "data": None
            }
        )

    LogService.info(f"开始同步处理图片：file_id={file_id} | 本地路径={image_path}")

    # 2. 调用模型服务处理图片（阻塞执行）
    model_service = ModelService()
    start_time = datetime.now()
    model_result = model_service.process_image(image_path, chat_history=[])
    processing_time = round((datetime.now() - start_time).total_seconds(), 1)  # 计算处理耗时

    # 3. 组装处理结果（与异步任务结果格式统一）
    processing_result = {
        "converted_text": model_result["converted_text"],
        "model_used": model_result["model_used"],
        "processing_time": processing_time,
        "token_consumed": model_result["token_consumed"],
        "file_id": file_id,
        "user_id": user_id
    }
    LogService.info(f"同步处理完成：file_id={file_id} | Token消耗={processing_result['token_consumed']}")

    # 4. 更新数据库处理结果
    db = Database()
    db.update_image_processing_result(file_id, processing_result)
    db.close()

    # 5. 返回处理结果
    return JSONResponse({
        "code": 200,
        "message": "图片同步处理成功",
        "data": processing_result
    })


@router.post("/image/process-async")
async def process_image_async(
        file_id: str = Form(...),
        user_id: str = Form(default="test_user_001")
):
    """图片异步处理接口：提交任务后立即返回（适合大图片/高并发）"""
    # 1. 先验证图片是否存在
    db = Database()
    image_info = db.get_image(file_id)
    db.close()

    if not image_info or not image_info.get("local_path") or not Path(image_info["local_path"]).exists():
        return JSONResponse(
            status_code=404,
            content={
                "code": 404,
                "message": f"图片不存在（file_id={file_id}）",
                "data": None
            }
        )

    # 2. 提交 Celery 异步任务（不阻塞，立即返回任务ID）
    from .tasks import process_image_task  # 导入异步任务函数
    task = process_image_task.delay(file_id=file_id, user_id=user_id)  # 延迟执行任务

    # 3. 组装任务提交结果（包含查询地址）
    task_result = {
        "file_id": file_id,
        "task_id": task.id,  # Celery 生成的任务ID
        "query_url": f"{settings.base_url}{settings.api_v1_prefix}/image/task/{task.id}",  # 状态查询地址
        "submit_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "tip": "任务处理中，可通过 query_url 查询实时状态"
    }
    LogService.info(f"异步任务提交成功：task_id={task.id} | file_id={file_id}")

    # 4. 返回 202 状态码（表示任务已接收，正在处理）
    return JSONResponse({
        "code": 202,
        "message": "异步处理任务已提交",
        "data": task_result
    })


@router.get("/image/task/{task_id}")
async def get_task_status(task_id: str):
    """异步任务状态查询接口（兼容版）：修复Celery版本属性差异问题"""
    # 1. 通过 Celery AsyncResult 获取任务结果对象
    task_result = AsyncResult(task_id, app=celery_app)

    # 2. 基础任务信息（兼容不同Celery版本的属性差异）
    submit_time = None
    # 优先检查是否有 date_created 属性（新版本Celery）
    if hasattr(task_result, "date_created") and task_result.date_created:
        submit_time = task_result.date_created.isoformat()
    # 若没有，检查是否有 timestamp 属性（旧版本Celery）
    elif hasattr(task_result, "timestamp") and task_result.timestamp:
        submit_time = datetime.fromtimestamp(task_result.timestamp).isoformat()
    # 若都没有，用当前时间近似（极端情况）
    else:
        submit_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    task_data = {
        "task_id": task_id,
        "status": task_result.status,  # 任务状态：PENDING/RUNNING/SUCCESS/FAILURE
        "submit_time": submit_time,
        "finish_time": task_result.date_done.isoformat() if (
                    task_result.date_done and task_result.status in ["SUCCESS", "FAILURE"]) else None,
        "result": None,  # 成功时存储处理结果
        "error": None,  # 失败时存储错误信息
        "tip": ""  # 状态提示
    }

    # 3. 按任务状态补充详细信息
    match task_result.status:
        case "SUCCESS":
            # 任务成功：返回完整处理结果
            task_data["result"] = task_result.result
            task_data["finish_time"] = task_result.date_done.isoformat()
            task_data["tip"] = "任务已完成，可查看 result 字段获取处理结果"
            LogService.info(
                f"任务查询成功（已完成）：task_id={task_id} | file_id={task_result.result.get('file_id', '未知')}")

        case "FAILURE":
            # 任务失败：提取错误信息（兼容异常对象的字符串转换）
            task_data["error"] = str(task_result.result) if task_result.result else "未知错误"
            task_data["finish_time"] = task_result.date_done.isoformat()
            task_data["tip"] = "任务执行失败，可查看 error 字段获取原因"
            LogService.error(f"任务查询成功（已失败）：task_id={task_id} | 错误信息={task_data['error'][:50]}...")

        case "RUNNING":
            # 任务执行中：提示后续操作
            task_data["tip"] = "任务正在执行，建议2秒后再次查询状态"
            LogService.info(f"任务查询成功（执行中）：task_id={task_id}")

        case "PENDING":
            # 任务等待中：排查方向提示
            task_data["tip"] = "任务等待执行，若长期处于此状态，请检查Celery Worker是否正常运行"
            LogService.info(f"任务查询成功（等待中）：task_id={task_id}")

        case _:
            # 未知状态（如 RETRY/REVOKED）：通用提示
            task_data["error"] = f"未知任务状态：{task_result.status}"
            task_data["tip"] = "请检查Celery Worker日志或联系管理员排查"
            LogService.warning(f"任务查询成功（未知状态）：task_id={task_id} | 状态={task_result.status}")

    # 4. 返回标准格式响应
    return JSONResponse({
        "code": 200,
        "message": "任务状态查询成功",
        "data": task_data
    })
