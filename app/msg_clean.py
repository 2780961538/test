import asyncio
from typing import List, Dict
from pathlib import Path
import aiofiles
from app.function import upload_multiple_images, process_multiple_async_concurrent

async def process_files(file_paths: List[str], user_id: str = "default_user") -> List[Dict]:
    """并发处理多个文件路径"""
    print(f"调试: 进入 process_files, 文件路径列表: {file_paths}")
    allowed_mime = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
        ".bmp": "image/bmp",
        ".wav": "audio/wav",
        ".mp3": "audio/mpeg"
    }

    # 创建 UploadFile 对象列表，并记录无效文件
    upload_files = []
    results = []
    for path_str in file_paths:
        path = Path(path_str)
        if path.is_file() and path.suffix.lower() in allowed_mime:
            print(f"调试: 检测到有效文件路径: {path_str}")
            async with aiofiles.open(path, 'rb') as f:
                file_content = await f.read()
            file_obj = type('MockUploadFile', (), {
                'filename': path.name,
                'content_type': allowed_mime[path.suffix.lower()],
                'read': lambda self: asyncio.ensure_future(asyncio.sleep(0, result=file_content))
            })()
            upload_files.append(file_obj)
            results.append({"original_path": path_str})  # 占位，稍后更新
        else:
            print(f"调试: 文件路径 {path_str} 无效或不支持")
            results.append({"original_path": path_str, "content": f"处理失败: 文件无效或不支持的格式 {path.suffix.lower()}"})
            upload_files.append(None)  # 占位，保持索引一致

    # 过滤掉 None，只上传有效文件
    valid_upload_files = [f for f in upload_files if f is not None]
    print(f"调试: 有效文件数量: {len(valid_upload_files)}")

    # 上传有效文件
    file_ids = []
    if valid_upload_files:
        upload_result = await upload_multiple_images(valid_upload_files, user_id)
        print(f"调试: 上传结果: {upload_result}")

        if upload_result["code"] == 200:
            # 处理上传成功的文件
            success_files = upload_result["data"]["success"]
            for idx, upload in enumerate(success_files):
                # 找到对应的原始文件路径
                valid_idx = [i for i, f in enumerate(upload_files) if f is not None][idx]
                results[valid_idx].update({
                    "file_id": upload["file_id"],
                    "file_url": upload["file_url"]
                })
            # 处理上传失败的文件
            for fail in upload_result["data"]["fail"]:
                for idx, f in enumerate(upload_files):
                    if f is not None and f.filename == fail["filename"]:
                        results[idx].update({"content": f"上传失败: {fail['reason']}"})
        else:
            # 上传完全失败
            for idx, f in enumerate(upload_files):
                if f is not None:
                    results[idx].update({"content": "上传失败: 服务端错误"})
    else:
        print(f"调试: 无有效文件需要上传")

    # 处理上传成功的文件
    valid_file_ids = [r["file_id"] for r in results if "file_id" in r]
    if valid_file_ids:
        process_result = await process_multiple_async_concurrent(valid_file_ids, user_id)
        print(f"调试: 处理结果: {process_result}")
        if process_result["code"] == 200:
            for res in process_result["data"]["results"]:
                for r in results:
                    if r.get("file_id") == res["file_id"]:
                        if "error" not in res:
                            r["content"] = res.get("converted_text", "无转换文本")
                        else:
                            r["content"] = f"处理失败: {res.get('error', '未知错误')}"
    else:
        print(f"调试: 无文件需要处理")

    return results

async def clean_msg(msg: List[Dict]) -> List[Dict]:
    """清洗消息列表，处理文本和非文本内容，并发处理非文本文件"""
    print(f"调试: 进入 clean_msg 函数, 输入消息: {msg}")
    msg_clear = []

    # 收集所有非文本文件路径
    non_text_files = []
    non_text_indices = []
    for idx, item in enumerate(msg):
        print(f"调试: 处理消息项: {item}")
        role = item.get("role", "unknown")
        content = item.get("content", "")
        msg_type = item.get("type", "")

        if msg_type == "text":
            msg_clear.append({"role": role, "content": content})
            print(f"调试: 文本消息已添加: {role}, {content}")
        elif msg_type == "not_text":
            non_text_files.append(content)
            non_text_indices.append((idx, role))
            print(f"调试: 收集非文本消息: {content}")
        else:
            print(f"调试: 未知消息类型: {msg_type}, 跳过")

    # 并发处理所有非文本文件
    if non_text_files:
        process_results = await process_files(non_text_files)
        print(f"调试: 非文本文件处理结果: {process_results}")
        # 将处理结果按原始顺序插入
        for idx, role in non_text_indices:
            result = next((r for r in process_results if r.get("original_path") == msg[idx]["content"]), None)
            if result:
                msg_clear.insert(idx, {"role": role, "content": result.get("content", "处理失败: 未知错误")})
                print(f"调试: 非文本消息处理后插入: {role}, {result.get('content')}")
            else:
                msg_clear.insert(idx, {"role": role, "content": "处理失败: 结果未找到"})
                print(f"调试: 非文本消息处理失败: {role}, 结果未找到")

    print(f"调试: 清洗完成, 结果: {msg_clear}")
    return msg_clear

if __name__ == "__main__":
    # 测试用例
    test_msg = [
        {"role": "user", "content": "你好", "type": "text"},
        {"role": "user", "content": "./test_img/test1.jpg", "type": "not_text"},
        {"role": "user", "content": "./test_img/test2.jpg", "type": "not_text"},
        {"role": "user", "content": "./test_img/test3.jpg", "type": "not_text"},
        {"role": "user", "content": "你好", "type": "text"},
        {"role": "user", "content": "你好", "type": "text"},
        {"role": "user", "content": "你好", "type": "text"}
    ]
    result = asyncio.run(clean_msg(test_msg))
    print(f"测试结果: {result}")