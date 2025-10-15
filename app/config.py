from pathlib import Path
from pydantic_settings import BaseSettings
from pydantic import Field

BASE_DIR = Path(__file__).parent.parent.absolute()


class Settings(BaseSettings):
    """application global configuration"""
    api_v1_prefix: str = "/api/v1"
    host: str = "0.0.0.0"
    port: int = 8000
    debug: bool = False
    base_url: str = f"http://{host}:{port}"
    max_upload_files: int = 10

    db_host: str = Field(default="kf.ailingsu.com")
    db_user: str = Field(default="taiyi_ai_dev")
    db_password: str = Field(default="n68dzBx5jF5kSzJs")
    db_name: str = Field(default="taiyi_ai_dev")
    db_port: int = Field(default=3306)

    redis_host: str = Field(default="kf.ailingsu.com")
    redis_port: int = Field(default=6379)
    redis_password: str = Field(default="delluser")
    redis_db: int = Field(default=12)

    vision_model: str = Field(default="Qwen/Qwen3-Omni-30B-A3B-Instruct")
    api_token: str = Field(default="sk-aprkowokfbpnaxwqugryseawqyidqqrtuifmlwyuzpdgjehl")
    max_image_size: int = Field(default=10 * 1024 * 1024)
    supported_formats: list[str] = Field(default=[".jpg", ".jpeg", ".png", ".webp", ".bmp", ".wav", ".mp3"])

    upload_dir: Path = BASE_DIR / "uploads"
    log_dir: Path = BASE_DIR / "logs"
    test_img_dir: Path = BASE_DIR / "test_img"
    default_test_image_path: Path = test_img_dir / "test1.jpg"

    class Config:
        env_file = BASE_DIR / ".env"
        env_file_encoding = "utf-8"


settings = Settings()

[dir.mkdir(exist_ok=True, parents=True) for dir in [
    settings.upload_dir,
    settings.log_dir,
    settings.test_img_dir
]]
