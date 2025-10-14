from pathlib import Path
from pydantic_settings import BaseSettings
from pydantic import Field

# 项目根目录：module-10-image-port/（app文件夹的父目录）
BASE_DIR = Path(__file__).parent.parent.absolute()

class Settings(BaseSettings):
    """应用全局配置"""
    # -------------------------- API基础配置 --------------------------
    api_v1_prefix: str = "/api/v1"
    host: str = "0.0.0.0"  # 关键修复：Windows系统使用127.0.0.1而非0.0.0.0
    port: int = 8000
    debug: bool = False
    base_url: str = f"http://{host}:{port}"  # 接口基础地址

    # -------------------------- 数据库配置 --------------------------
    db_host: str = Field(default="kf.ailingsu.com", description="MySQL主机")
    db_user: str = Field(default="taiyi_ai_dev", description="MySQL用户名")
    db_password: str = Field(default="n68dzBx5jF5kSzJs", description="MySQL密码")
    db_name: str = Field(default="taiyi_ai_dev", description="MySQL数据库名")
    db_port: int = Field(default=3306, description="MySQL端口")

    # -------------------------- Redis配置 --------------------------
    redis_host: str = Field(default="kf.ailingsu.com", description="Redis主机")
    redis_port: int = Field(default=6379, description="Redis端口")
    redis_password: str = Field(default="delluser", description="Redis密码")
    redis_db: int = Field(default=12, description="Redis数据库编号")

    # -------------------------- 模型配置 --------------------------
    vision_model: str = Field(default="Qwen/Qwen3-Omni-30B-A3B-Instruct", description="视觉模型")
    api_token: str = Field(default="sk-aprkowokfbpnaxwqugryseawqyidqqrtuifmlwyuzpdgjehl", description="SiliconFlow API令牌")
    chat_history_length: int = Field(default=10, description="历史聊天记录条数")
    max_image_size: int = Field(default=10 * 1024 * 1024, description="最大图片大小（10MB）")
    supported_formats: list[str] = Field(default=[".jpg", ".jpeg", ".png", ".webp", ".bmp", ".wav", ".mp3"], description="支持的图片格式")

    # -------------------------- 路径配置 --------------------------
    upload_dir: Path = BASE_DIR / "uploads"        # 根目录/uploads/
    log_dir: Path = BASE_DIR / "logs"              # 根目录/logs/
    test_img_dir: Path = BASE_DIR / "test_img"     # 根目录/test_img/
    default_test_image_path: Path = test_img_dir / "test1.jpg"  # 默认测试图片

    class Config:
        env_file = BASE_DIR / ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


# 初始化配置
settings = Settings()

# 自动创建目录
[dir_path.mkdir(exist_ok=True, parents=True)
 for dir_path in [settings.upload_dir, settings.log_dir, settings.test_img_dir]]
