import requests
from datetime import datetime
import time
from pathlib import Path
from app.config import settings

# 接口地址（从配置文件动态获取）
UPLOAD_IMAGE_URL = f"{settings.base_url}{settings.api_v1_prefix}/image/upload"
PROCESS_IMAGE_SYNC_URL = f"{settings.base_url}{settings.api_v1_prefix}/image/process"
PROCESS_IMAGE_ASYNC_URL = f"{settings.base_url}{settings.api_v1_prefix}/image/process-async"

# 全局变量存储测试过程中的关键数据（避免重复上传）
TEST_FILE_ID = None


def get_file_mime_type(file_path: Path) -> str:
    """获取文件MIME类型"""
    file_ext = file_path.suffix.lower()
    mime_map = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
        ".bmp": "image/bmp"
    }
    return mime_map.get(file_ext, "application/octet-stream")


def validate_test_image() -> Path | None:
    """验证测试图片的合法性"""
    test_image = settings.default_test_image_path

    # 验证存在性
    if not test_image.exists():
        print(f"❌ 测试图片不存在：{test_image}")
        return None

    # 验证格式
    file_ext = test_image.suffix.lower()
    if file_ext not in settings.supported_formats:
        print(f"❌ 不支持的格式：{file_ext}（支持：{settings.supported_formats}）")
        return None

    # 验证大小
    file_size = test_image.stat().st_size
    if file_size > settings.max_image_size:
        max_mb = settings.max_image_size / 1024 / 1024
        print(f"❌ 图片过大：{file_size / 1024 / 1024:.2f}MB（最大：{max_mb}MB）")
        return None

    print(f"✅ 测试图片验证通过：{test_image.name}")
    return test_image


# ------------------------------ Pytest测试用例 ------------------------------
def test_1_upload_image():
    """测试1：上传图片（前置步骤，为后续测试准备file_id）"""
    global TEST_FILE_ID
    test_image = validate_test_image()
    assert test_image is not None, "图片验证失败"

    # 构造上传参数
    file_name = test_image.name
    mime_type = get_file_mime_type(test_image)
    files = {"file": (file_name, open(test_image, "rb"), mime_type)}
    data = {"user_id": "test_user_001"}

    # 发送上传请求
    response = requests.post(UPLOAD_IMAGE_URL, files=files, data=data, timeout=30)
    files["file"][1].close()  # 关闭文件流

    # Pytest断言：验证响应状态
    assert response.status_code == 200, f"上传接口状态码错误：{response.status_code}"

    response_data = response.json()
    assert response_data.get("code") == 200, f"上传业务码错误：{response_data.get('message')}"

    TEST_FILE_ID = response_data["data"].get("file_id")
    assert TEST_FILE_ID is not None, "上传成功但未返回file_id"

    print(f"✅ 测试1通过：file_id={TEST_FILE_ID}")


def test_2_query_image_info():
    """测试2：查询图片信息（依赖测试1的file_id）"""
    assert TEST_FILE_ID is not None, "请先执行test_1_upload_image获取file_id"

    query_url = f"{settings.base_url}{settings.api_v1_prefix}/image/{TEST_FILE_ID}"
    response = requests.get(query_url, timeout=10)

    # 断言响应合法性
    assert response.status_code == 200, f"查询接口状态码错误：{response.status_code}"

    response_data = response.json()
    assert response_data.get("code") == 200, f"查询业务码错误：{response_data.get('message')}"

    # 断言返回数据完整性
    assert response_data["data"]["file_id"] == TEST_FILE_ID, "返回的file_id不匹配"
    assert response_data["data"]["file_url"] is not None, "返回数据缺少file_url"

    print(f"✅ 测试2通过：图片信息查询正常")


def test_3_process_sync():
    """测试3：同步处理图片（依赖测试1的file_id）"""
    assert TEST_FILE_ID is not None, "请先执行test_1_upload_image获取file_id"

    data = {"file_id": TEST_FILE_ID, "user_id": "test_user_001"}
    response = requests.post(PROCESS_IMAGE_SYNC_URL, data=data, timeout=180)

    # 断言响应合法性
    assert response.status_code == 200, f"同步处理接口状态码错误：{response.status_code}"

    response_data = response.json()
    assert response_data.get("code") == 200, f"同步处理业务码错误：{response_data.get('message')}"

    # 断言处理结果完整性
    result = response_data["data"]
    assert result["converted_text"] != "", "同步处理未返回描述文本"
    assert result["token_consumed"] >= 0, "Token消耗值异常"

    print(f"✅ 测试3通过：同步处理完成（Token消耗：{result['token_consumed']}）")


def test_4_process_async():
    """测试4：异步处理图片（依赖测试1的file_id）"""
    assert TEST_FILE_ID is not None, "请先执行test_1_upload_image获取file_id"

    # 1. 提交异步任务
    data = {"file_id": TEST_FILE_ID, "user_id": "test_user_001"}
    response = requests.post(PROCESS_IMAGE_ASYNC_URL, data=data, timeout=30)

    assert response.status_code == 200, f"异步提交接口状态码错误：{response.status_code}"

    response_data = response.json()
    assert response_data.get("code") == 202, f"异步提交业务码错误：{response_data.get('message')}"

    task_id = response_data["data"]["task_id"]
    query_url = response_data["data"]["query_url"]
    assert task_id and query_url, "异步提交缺少任务信息"

    # 2. 轮询任务状态（最多30次，间隔2秒）
    max_attempts = 30
    attempt_interval = 2
    task_result = None

    for attempt in range(1, max_attempts + 1):
        if attempt > 1:
            time.sleep(attempt_interval)

        task_response = requests.get(query_url, timeout=10)
        assert task_response.status_code == 200, f"任务查询状态码错误：{task_response.status_code}"

        task_data = task_response.json()
        assert task_data.get("code") == 200, f"任务查询业务码错误：{task_data.get('message')}"

        # 用match/case处理任务状态
        match task_data["data"]["status"]:
            case "SUCCESS":
                task_result = task_data["data"]["result"]
                break
            case "FAILURE":
                assert False, f"异步任务失败：{task_data['data']['error']}"
            case "PENDING" | "RUNNING":
                print(f"⏳ 任务等待中（{attempt}/{max_attempts}次）")
            case _:
                assert False, f"未知任务状态：{task_data['data']['status']}"

    # 断言异步处理结果
    assert task_result is not None, "异步任务超时未完成"
    assert task_result["converted_text"] != "", "异步处理未返回描述文本"

    print(f"✅ 测试4通过：异步处理完成（耗时：{task_result['processing_time']}秒）")