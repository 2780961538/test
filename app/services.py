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
        logger = logging.getLogger("media_api")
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
    """调用SiliconFlow API的模型服务类，支持图像和音频处理"""

    def __init__(self):
        """初始化模型服务，设置API地址和请求头"""
        self.api_url = "https://api.siliconflow.cn/v1/chat/completions"
        self.headers = {
            "Authorization": f"Bearer {settings.api_token}",
            "Content-Type": "application/json"
        }
        # 验证API Token
        self.has_valid_token = bool(settings.api_token and settings.api_token.strip())
        # 支持的媒体类型和对应的MIME类型
        self.supported_media = {
            '.jpg': 'image/jpeg',
            '.jpeg': 'image/jpeg',
            '.png': 'image/png',
            '.mp3': 'audio/mpeg',
            '.wav': 'audio/wav'
        }

    def process_image(self, media_path: Path, chat_history: list[dict]) -> dict:
        """
        处理图片或音频并返回模型描述结果

        Args:
            media_path: 图片或音频本地路径
            chat_history: 聊天历史记录

        Returns:
            包含媒体描述结果的字典
        """
        media_type = 'image' if media_path.suffix.lower() in ['.jpg', '.jpeg', '.png'] else 'audio'
        LogService.info(f"开始调用模型：路径={media_path.name} | 模型={settings.vision_model} | 类型={media_type}")

        # 验证API令牌
        if not self.has_valid_token:
            return {
                "converted_text": "未配置有效的SiliconFlow API Token",
                "token_consumed": 0,
                "model_used": settings.vision_model
            }

        # 验证文件存在性
        if not media_path.exists():
            return {
                "converted_text": f"{media_type.capitalize()}文件不存在：{media_path}",
                "token_consumed": 0,
                "model_used": settings.vision_model
            }

        # 验证文件大小
        media_size = media_path.stat().st_size
        size_exceeds_limit = media_size > settings.max_image_size
        if size_exceeds_limit:
            return {
                "converted_text": f"{media_type.capitalize()}文件过大（{media_size / 1024 / 1024:.1f}MB），最大支持{settings.max_image_size / 1024 / 1024:.1f}MB",
                "token_consumed": 0,
                "model_used": settings.vision_model
            }

        # 验证文件扩展名
        if media_path.suffix.lower() not in self.supported_media:
            return {
                "converted_text": f"不支持的{media_type}格式：{media_path.suffix}",
                "token_consumed": 0,
                "model_used": settings.vision_model
            }

        # Base64编码
        media_base64 = encode(media_path)

        # 构建请求内容
        content = []
        if media_type == 'image':
            content.append({
                "type": "image_url",
                "image_url": {"url": f"data:{self.supported_media[media_path.suffix.lower()]};base64,{media_base64}"}
            })
            content.append({"type": "text", "text": "详细描述图片内容（主体、颜色、背景、场景），用中文完整回答"})
        else:  # audio
            content.append({
                "type": "audio_url",
                "audio_url": {"url": f"data:{self.supported_media[media_path.suffix.lower()]};base64,{media_base64}"}
            })
            content.append({"type": "text", "text": "识别语音内容，完整的输出语音内容，不需要其他的输出"})

        # 构建请求
        payload = {
            "model": settings.vision_model,
            "messages": [
                {
                    "role": "user",
                    "content": content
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
        if response.ok:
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
        test_media = settings.default_test_image_path

        if test_media.exists():
            print(f"调用模型处理媒体：{test_media.name}")
            result = model_service.process_image(test_media, [])
            print(f"✅ 模型调用成功！")
            print(f"Token消耗：{result['token_consumed']}")
            print(f"真实描述：\n{result['converted_text'][:200]}...")
        else:
            print(f"⚠️ 测试媒体文件不存在：{test_media}")
    else:
        print("⚠️ 未配置API_TOKEN，无法测试模型")