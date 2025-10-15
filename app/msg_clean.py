
import asyncio
from typing import List, Dict
from pathlib import Path
import aiofiles
from app.function import upload_multiple_images, process_multiple_async_concurrent


async def process(content: str) -> str:
    """处理非文本内容，返回处理后的文本内容"""
    print(f"调试: 进入 process 函数, 内容: {content}")
    allowed_mime = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
        ".bmp": "image/bmp",
        ".wav": "audio/wav",
        ".mp3": "audio/mpeg"
    }

    # 检查是否为本地文件路径
    path = Path(content)
    if path.is_file() and path.suffix.lower() in allowed_mime:
        print(f"调试: 检测到本地文件路径: {content}")
        # 模拟 UploadFile 对象
        async with aiofiles.open(content, 'rb') as f:
            file_content = await f.read()
        file_obj = type('MockUploadFile', (), {
            'filename': path.name,
            'content_type': allowed_mime[path.suffix.lower()],
            'read': lambda self: asyncio.ensure_future(asyncio.sleep(0, result=file_content))
        })()

        # 上传文件
        upload_result = await upload_multiple_images([file_obj], user_id="default_user")
        print(f"调试: 上传结果: {upload_result}")

        if upload_result["code"] == 200 and upload_result["data"]["success"]:
            file_id = upload_result["data"]["success"][0]["file_id"]
            # 处理上传的文件
            process_result = await process_multiple_async_concurrent([file_id], user_id="default_user")
            print(f"调试: 处理结果: {process_result}")

            if process_result["code"] == 200 and process_result["data"]["results"]:
                result = process_result["data"]["results"][0]
                if "error" not in result:
                    return result.get('converted_text', '无转换文本')
                else:
                    return f"处理失败: {result.get('error', '未知错误')}"
            else:
                return "处理失败: 无有效结果"
        else:
            return "上传失败"

    # 如果是 URL  请求url保存到本地 ./temp 中


async def clean_msg(msg: List[Dict]) -> List[Dict]:
    """清洗消息列表，处理文本和非文本内容"""
    print(f"调试: 进入 clean_msg 函数, 输入消息: {msg}")
    msg_clear = []

    for item in msg:
        print(f"调试: 处理消息项: {item}")
        role = item.get("role", "unknown")
        content = item.get("content", "")
        msg_type = item.get("type", "")

        if msg_type == "text":
            msg_clear.append({"role": role, "content": content})
            print(f"调试: 文本消息已添加: {role}, {content}")
        elif msg_type == "not_text":
            content_txt = await process(content)
            msg_clear.append({"role": role, "content": content_txt})
            print(f"调试: 非文本消息处理后已添加: {role}, {content_txt}")
        else:
            print(f"调试: 未知消息类型: {msg_type}, 跳过")

    print(f"调试: 清洗完成, 结果: {msg_clear}")
    return msg_clear


if __name__ == "__main__":
    # 测试用例
    test_msg = [
        {"role": "user", "content": "你好", "type": "text"},
        {"role": "user", "content": "./test1.jpg", "type": "not_text"},
        # {"role": "user", "content": "http://0.0.0.0:8000/static/images/img_4932299dcaaa.jpg", "type": "not_text"}
    ]
    result = asyncio.run(clean_msg(test_msg))
    print(f"测试结果: {result}")