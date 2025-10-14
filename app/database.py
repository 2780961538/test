from mysql.connector import connect, Error
from .config import settings
from .services import LogService
from datetime import datetime
from decimal import Decimal


class Database:
    """数据库操作类，提供图片相关数据的CRUD操作（支持本地路径存储）"""

    def __init__(self):
        """初始化数据库连接"""
        self.conn = None
        self.cursor = None

        connection_params = {
            "host": settings.db_host,
            "port": settings.db_port,
            "user": settings.db_user,
            "password": settings.db_password,
            "database": settings.db_name,
            "charset": "utf8mb4"
        }

        # 尝试建立数据库连接
        self.conn = connect(**connection_params)
        self.cursor = self.conn.cursor(dictionary=True)
        LogService.info("✅ 数据库连接成功")

    def _serialize_result(self, result: dict) -> dict:
        """处理非JSON可序列化类型"""
        if not result:
            return {}

        serialized = {}
        for key, value in result.items():
            match value:
                case datetime():
                    serialized[key] = value.strftime("%Y-%m-%d %H:%M:%S")
                case Decimal():
                    serialized[key] = float(value)
                case None:
                    serialized[key] = ""
                case _:
                    serialized[key] = value
        return serialized

    def get_image(self, file_id: str) -> dict | None:
        """查询图片信息（包含本地路径）"""
        # 检查表存在性
        self.cursor.execute("SHOW TABLES LIKE 'ai_img_speech_recognition'")
        table_exists = bool(self.cursor.fetchone())

        if not table_exists:
            LogService.error("表 ai_img_speech_recognition 不存在")
            return None

        # 检查必要字段（新增local_path检查）
        self.cursor.execute("DESCRIBE ai_img_speech_recognition")
        fields = [f["Field"] for f in self.cursor.fetchall()]
        required_fields = ["file_id", "file_url", "local_path", "create_at", "processing_time"]
        fields_missing = [f for f in required_fields if f not in fields]

        if fields_missing:
            LogService.error(f"表缺少字段：{fields_missing}")
            return None

        # 执行查询（包含local_path字段）
        select_sql = """
            SELECT file_id, file_url, local_path, converted_text, 
                   create_at, processing_time, model_used, token_consumed
            FROM ai_img_speech_recognition 
            WHERE file_id = %s LIMIT 1
        """
        self.cursor.execute(select_sql, (file_id,))
        result = self.cursor.fetchone()

        if not result:
            LogService.info(f"图片不存在：file_id={file_id}")
            return None

        # 序列化结果
        serialized_result = self._serialize_result(result)
        LogService.info(f"查询成功：file_id={file_id}")
        return serialized_result

    def insert_image(self, file_type: str, file_id: str, file_url: str, local_path: str, user_id: str) -> bool:
        """插入图片记录（包含本地路径）"""
        insert_sql = """
            INSERT INTO ai_img_speech_recognition (
                file_type, file_id, file_url, local_path, user_id, converted_text,
                create_at, duration, model_used, processing_time, token_consumed
            ) VALUES (%s, %s, %s, %s, %s, '', NOW(), 0.0, '', 0.0, 0)
        """
        self.cursor.execute(insert_sql, (file_type, file_id, file_url, local_path, user_id))
        self.conn.commit()
        return True

    def update_image_processing_result(self, file_id: str, result: dict) -> bool:
        """更新图片处理结果"""
        update_sql = """
            UPDATE ai_img_speech_recognition 
            SET converted_text = %s, model_used = %s, processing_time = %s, token_consumed = %s
            WHERE file_id = %s
        """
        params = (
            result["converted_text"],
            result["model_used"],
            result["processing_time"],
            result["token_consumed"],
            file_id
        )
        self.cursor.execute(update_sql, params)
        self.conn.commit()
        return True

    def close(self):
        """关闭数据库连接"""
        if self.cursor:
            self.cursor.close()
        if self.conn and self.conn.is_connected():
            self.conn.close()
            LogService.info("🔌 数据库连接已关闭")
