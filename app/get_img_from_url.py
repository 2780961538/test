import requests
import os
import uuid
from urllib.parse import urlparse


def download_image(url, save_dir):
    """
    从指定URL下载图片并保存到指定目录，使用UUID重命名，自动检测格式
    参数:
        url: 图片的下载链接
        save_dir: 保存图片的目录路径
    返回:
        save_path: 保存成功的图片完整路径
    """
    # 发送GET请求获取图片数据
    response = requests.get(url)

    # 检查请求是否成功
    if response.status_code == 200:
        # 确保目录存在
        if not os.path.exists(save_dir):
            os.makedirs(save_dir)

        # 方法1: 从URL提取扩展名
        parsed_url = urlparse(url)
        url_ext = os.path.splitext(parsed_url.path)[1].lower()

        # 生成UUID文件名 + 正确扩展名
        filename = str(uuid.uuid4()) + url_ext
        save_path = os.path.join(save_dir, filename)

        # 将图片数据写入文件
        with open(save_path, 'wb') as f:
            f.write(response.content)

        print(f"图片下载成功: {save_path} (格式: {url_ext})")
        return save_path
    else:
        print(f"下载失败，状态码: {response.status_code}")
        return None


if __name__ == "__main__":
    # 测试URL和保存目录
    test_url = "https://alyfilebocket.oss-cn-beijing.aliyuncs.com/04163068d4c8e23d7b5d64b04dadc94cadfa713ef20838f7f7916c144ec14134.jpg"
    save_dir = "./temp"  # 保存到temp目录

    # 下载图片
    result_path = download_image(test_url, save_dir)

    # 输出结果
    if result_path:
        print(f"图片已保存到: {result_path}")
    else:
        print("下载失败！")