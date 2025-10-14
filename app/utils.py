from pathlib import Path
from base64 import b64encode
from typing import BinaryIO


def encode(image_path: Path) -> str:
    """
    将图片文件编码为base64字符串

    Args:
        image_path: 图片文件路径

    Returns:
        base64编码字符串
    """
    with open(image_path, "rb") as image_file:
        return b64encode(image_file.read()).decode("utf-8")


def validate_image_format(filename: str, supported_formats: list[str]) -> bool:
    """
    验证图片格式是否在支持的列表中

    Args:
        filename: 文件名
        supported_formats: 支持的格式列表

    Returns:
        格式是否支持的布尔值
    """
    has_extension = "." in filename
    if not has_extension:
        return False

    ext = filename.lower().split(".")[-1]
    return ext in supported_formats


def get_file_size(file: BinaryIO) -> int:
    """
    获取文件大小（字节）

    Args:
        file: 二进制文件对象

    Returns:
        文件大小（字节）
    """
    file.seek(0, 2)
    size = file.tell()
    file.seek(0)
    return size


# 工具函数测试入口
if __name__ == "__main__":
    # 测试图片编码功能（使用根目录/test_img/test2.jpg）
    from .config import settings

    test_image = settings.test_img_dir / "test2.jpg"

    image_exists = test_image.exists()
    if image_exists:
        print("测试图片编码...")
        encoded = encode(test_image)
        print(f"编码成功，长度: {len(encoded)}")
    else:
        print(f"测试图片不存在：{test_image}")

    # 测试格式验证
    print("\n测试格式验证...")
    test_formats = {
        "test.jpg": True,
        "image.PNG": True,
        "doc.pdf": False,
        "data.unknown": False
    }
    [print(f"{filename}: {'通过' if validate_image_format(filename, ['jpg', 'png']) == expected else '失败'}")
     for filename, expected in test_formats.items()]

    print("\n✅ 工具函数测试完成")
