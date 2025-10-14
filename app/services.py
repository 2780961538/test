from pathlib import Path
from datetime import datetime
import requests
import logging
from .config import settings
from .utils import encode


class LogService:
    """日志服务类，提供日志初始化和各类日志输出方法"""

    @staticmethod
    def init_logger():
        """初始化日志：同时输出到控制台和文件（持久化）"""
        logger = logging.getLogger("image_api")
        logger.setLevel(logging.INFO)
        logger.propagate = False  # 避免重复输出

        # 确保日志目录存在
        log_dir = settings.log_dir
        log_dir.mkdir(exist_ok=True, parents=True)

        # 日志文件路径（按日期分割）
        log_filename = log_dir / f"api-{datetime.now().strftime('%Y%m%d')}.log"

        # 避免重复添加处理器
        if not logger.handlers:
            # 处理器1：输出到文件（持久化）
            file_handler = logging.FileHandler(log_filename, encoding="utf-8")
            file_formatter = logging.Formatter(
                "%(asctime)s - %(name)s - %(levelname)s - %(module)s:%(lineno)d - %(message)s"
            )
            file_handler.setFormatter(file_formatter)
            logger.addHandler(file_handler)

            # 处理器2：输出到控制台（实时查看）
            console_handler = logging.StreamHandler()
            console_formatter = logging.Formatter(
                "%(asctime)s - %(levelname)s - %(message)s"
            )
            console_handler.setFormatter(console_formatter)
            logger.addHandler(console_handler)

        return logger

    # 初始化日志实例
    logger = init_logger()

    @staticmethod
    def info(message: str):
        """输出信息级日志"""
        LogService.logger.info(message)

    @staticmethod
    def error(message: str):
        """输出错误级日志"""
        LogService.logger.error(message)

    @staticmethod
    def warning(message: str):
        """输出警告级日志"""
        LogService.logger.warning(message)

    @staticmethod
    def debug(message: str):
        """输出调试级日志"""
        LogService.logger.debug(message)


class ModelService:
    """调用SiliconFlow API的模型服务类"""

    def __init__(self):
        """初始化模型服务，设置API地址和请求头"""
        self.api_url = "https://api.siliconflow.cn/v1/chat/completions"
        self.headers = {
            "Authorization": f"Bearer {settings.api_token}",
            "Content-Type": "application/json"
        }
        # 验证API Token
        self.has_valid_token = bool(settings.api_token and settings.api_token.strip())

    def process_image(self, image_path: Path, chat_history: list[dict]) -> dict:
        """
        处理图片并返回模型描述结果

        Args:
            image_path: 图片本地路径
            chat_history: 聊天历史记录

        Returns:
            包含图片描述结果的字典
        """
        LogService.info(f"开始调用模型：路径={image_path.name} | 模型={settings.vision_model}")

        # 验证API令牌
        if not self.has_valid_token:
            return {
                "converted_text": "未配置有效的SiliconFlow API Token",
                "token_consumed": 0,
                "model_used": settings.vision_model
            }

        # 验证图片存在性
        image_exists = image_path.exists()
        if not image_exists:
            return {
                "converted_text": f"图片文件不存在：{image_path}",
                "token_consumed": 0,
                "model_used": settings.vision_model
            }

        # 验证图片大小
        image_size = image_path.stat().st_size
        size_exceeds_limit = image_size > settings.max_image_size
        if size_exceeds_limit:
            return {
                "converted_text": f"图片过大（{image_size / 1024 / 1024:.1f}MB），最大支持{settings.max_image_size / 1024 / 1024:.1f}MB",
                "token_consumed": 0,
                "model_used": settings.vision_model
            }

        # Base64编码
        image_base64 = encode(image_path)

        # 构建请求
        payload = {
            "model": settings.vision_model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "详细描述图片内容（主体、颜色、背景、场景），用中文完整回答"},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_base64}"}}
                    ]
                }
            ],
            "max_tokens": 1000
        }

        # 发送请求
        response = requests.post(
            self.api_url,
            json=payload,
            headers=self.headers,
            timeout=60  # 模型请求超时（60秒）
        )

        # 处理响应
        response_ok = response.ok
        if response_ok:
            result = response.json()
            converted_text = result["choices"][0]["message"]["content"].strip()
            token_consumed = result.get("usage", {}).get("total_tokens", 0)

            LogService.info(f"模型调用成功：Token消耗={token_consumed} | 描述长度={len(converted_text)}字")
            return {
                "converted_text": converted_text,
                "token_consumed": token_consumed,
                "model_used": settings.vision_model
            }
        else:
            error_detail = response.json() if response.content else {"error": "API调用失败"}
            error_msg = error_detail.get("error", {}).get("message", "未知错误")
            return {
                "converted_text": f"API调用失败：{error_msg}",
                "token_consumed": 0,
                "model_used": settings.vision_model
            }


# 服务测试入口
if __name__ == "__main__":
    print("=" * 50)
    print("服务功能测试")
    print("=" * 50)
    LogService.info("测试日志信息")

    if settings.api_token:
        model_service = ModelService()
        test_image = settings.default_test_image_path

        image_exists = test_image.exists()
        if image_exists:
            print(f"调用模型处理图片：{test_image.name}")
            result = model_service.process_image(test_image, [])
            print(f"✅ 模型调用成功！")
            print(f"Token消耗：{result['token_consumed']}")
            print(f"真实描述：\n{result['converted_text'][:200]}...")
        else:
            print(f"⚠️ 测试图片不存在：{test_image}")
    else:
        print("⚠️ 未配置API_TOKEN，无法测试模型")
