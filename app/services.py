from pathlib import Path
from datetime import datetime
import requests
import logging
import aiohttp
import asyncio
from .config import settings
from .utils import encode


class LogService:
    """logging service for application"""

    @staticmethod
    def init_logger():
        """initialize logger with file and console handlers"""
        logger = logging.getLogger("image_api")
        logger.setLevel(logging.INFO)
        logger.propagate = False

        settings.log_dir.mkdir(exist_ok=True)
        log_file = settings.log_dir / f"api-{datetime.now().strftime('%Y%m%d')}.log"

        if not logger.handlers:
            file_handler = logging.FileHandler(log_file, encoding="utf-8")
            file_handler.setFormatter(logging.Formatter(
                "%(asctime)s - %(name)s - %(levelname)s - %(module)s:%(lineno)d - %(message)s"
            ))

            console_handler = logging.StreamHandler()
            console_handler.setFormatter(logging.Formatter(
                "%(asctime)s - %(levelname)s - %(message)s"
            ))

            logger.addHandler(file_handler)
            logger.addHandler(console_handler)

        return logger

    logger = init_logger()

    @staticmethod
    def info(message: str):
        """log info message"""
        LogService.logger.info(message)

    @staticmethod
    def error(message: str):
        """log error message"""
        LogService.logger.error(message)


class ModelService:
    """model service for image processing (sync + async)"""

    def __init__(self):
        """initialize model service with api config"""
        self.api_url = "https://api.siliconflow.cn/v1/chat/completions"
        self.headers = {
            "Authorization": f"Bearer {settings.api_token}",
            "Content-Type": "application/json"
        }
        self.media_types = {
            '.jpg': 'image/jpeg',
            '.jpeg': 'image/jpeg',
            '.png': 'image/png',
            '.mp3': 'audio/mpeg',
            '.wav': 'audio/wav'
        }
        self.timeout = 120

    def process_image(self, path: Path, chat_history: list) -> dict:
        """process image synchronously"""
        start_time = datetime.now()
        result = self._process_sync(path, chat_history)
        processing_time = (datetime.now() - start_time).total_seconds()
        return {** result, "processing_time": round(processing_time, 2)}

    async def process_image_async(self, path: Path, chat_history: list) -> dict:
        """process image asynchronously"""
        start_time = datetime.now()
        result = await asyncio.wait_for(
            self._process_async_wrapper(path, chat_history),
            timeout=self.timeout + 10
        )
        processing_time = (datetime.now() - start_time).total_seconds()
        return {**result, "processing_time": round(processing_time, 2)}

    async def _process_async_wrapper(self, path: Path, chat_history: list) -> dict:
        """async processing wrapper with session management"""
        async with aiohttp.ClientSession() as session:
            return await self._process_async(path, chat_history, session)

    def _process_sync(self, path: Path, chat_history: list) -> dict:
        """core sync processing logic"""
        ext = path.suffix.lower()
        media_type = 'image' if ext in ['.jpg', '.jpeg', '.png'] else 'audio'

        match settings.api_token:
            case "":
                return {"converted_text": "missing api token", "token_consumed": 0, "model_used": settings.vision_model, "error": "missing api token"}
        match path.exists():
            case False:
                return {"converted_text": f"file not found: {path}", "token_consumed": 0, "model_used": settings.vision_model, "error": f"file not found: {path}"}
        match path.stat().st_size > settings.max_image_size:
            case True:
                return {"converted_text": f"file too large: {path.stat().st_size / 1024 / 1024:.1f}mb", "token_consumed": 0, "model_used": settings.vision_model, "error": "file too large"}
        match ext in self.media_types:
            case False:
                return {"converted_text": f"unsupported format: {ext}", "token_consumed": 0, "model_used": settings.vision_model, "error": "unsupported format"}

        content = [{
            "type": f"{media_type}_url",
            f"{media_type}_url": {"url": f"data:{self.media_types[ext]};base64,{encode(path)}"}
        }]
        content.append({
            "type": "text",
            "text": "详细描述图片内容（主体、颜色、背景、场景），用中文完整回答" if media_type == 'image' else "识别语音内容，完整的输出语音内容，不需要其他的输出"
        })

        response = requests.post(
            self.api_url,
            json={"model": settings.vision_model, "messages": [{"role": "user", "content": content}], "max_tokens": 1000},
            headers=self.headers,
            timeout=self.timeout
        )
        response.raise_for_status()
        result = response.json()
        return {
            "converted_text": result["choices"][0]["message"]["content"].strip(),
            "token_consumed": result.get("usage", {}).get("total_tokens", 0),
            "model_used": settings.vision_model
        }

    async def _process_async(self, path: Path, chat_history: list, session: aiohttp.ClientSession) -> dict:
        """core async processing logic"""
        ext = path.suffix.lower()
        media_type = 'image' if ext in ['.jpg', '.jpeg', '.png'] else 'audio'

        match settings.api_token:
            case "":
                return {"converted_text": "missing api token", "token_consumed": 0, "model_used": settings.vision_model, "error": "missing api token"}
        match path.exists():
            case False:
                return {"converted_text": f"file not found: {path}", "token_consumed": 0, "model_used": settings.vision_model, "error": f"file not found: {path}"}
        match path.stat().st_size > settings.max_image_size:
            case True:
                return {"converted_text": f"file too large: {path.stat().st_size / 1024 / 1024:.1f}mb", "token_consumed": 0, "model_used": settings.vision_model, "error": "file too large"}
        match ext in self.media_types:
            case False:
                return {"converted_text": f"unsupported format: {ext}", "token_consumed": 0, "model_used": settings.vision_model, "error": "unsupported format"}

        content = [{
            "type": f"{media_type}_url",
            f"{media_type}_url": {"url": f"data:{self.media_types[ext]};base64,{encode(path)}"}
        }]
        content.append({
            "type": "text",
            "text": "详细描述图片内容（主体、颜色、背景、场景），用中文完整回答" if media_type == 'image' else "识别语音内容，完整的输出语音内容，不需要其他的输出"
        })

        async with session.post(
            self.api_url,
            json={"model": settings.vision_model, "messages": [{"role": "user", "content": content}], "max_tokens": 1000},
            headers=self.headers,
            timeout=self.timeout
        ) as response:
            response.raise_for_status()
            result = await response.json()
            return {
                "converted_text": result["choices"][0]["message"]["content"].strip(),
                "token_consumed": result.get("usage", {}).get("total_tokens", 0),
                "model_used": settings.vision_model
            }
