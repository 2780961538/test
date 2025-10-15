from mysql.connector import connect
from .config import settings
from datetime import datetime
from decimal import Decimal


class Database:
    """database operations handler for image processing"""

    def __init__(self):
        """initialize database connection"""
        self.conn = connect(
            host=settings.db_host,
            port=settings.db_port,
            user=settings.db_user,
            password=settings.db_password,
            database=settings.db_name,
            charset="utf8mb4"
        )
        self.cursor = self.conn.cursor(dictionary=True)

    def _serialize(self, result: dict) -> dict:
        """serialize database result to json-compatible format"""
        if not result:
            return {}

        serialized = {}
        for k, v in result.items():
            match v:
                case datetime():
                    serialized[k] = v.strftime("%Y-%m-%d %H:%M:%S")
                case Decimal():
                    serialized[k] = float(v)
                case _:
                    serialized[k] = v or ""
        return serialized

    def get_image(self, file_id: str) -> dict:
        """get image info with local_path by file_id"""
        self.cursor.execute("""
            SELECT file_id, file_url, local_path, converted_text,
                   create_at, processing_time, model_used, token_consumed
            FROM ai_img_speech_recognition
            WHERE file_id = %s LIMIT 1
        """, (file_id,))
        return self._serialize(self.cursor.fetchone() or {})

    def insert_image(self, file_type: str, file_id: str, file_url: str, local_path: str, user_id: str) -> bool:
        """insert new image record with local_path"""
        self.cursor.execute("""
            INSERT INTO ai_img_speech_recognition (
                file_type, file_id, file_url, local_path, user_id, converted_text,
                create_at, duration, model_used, processing_time, token_consumed
            ) VALUES (%s, %s, %s, %s, %s, '', NOW(), 0.0, '', 0.0, 0)
        """, (file_type, file_id, file_url, local_path, user_id))
        return True

    def update_image_processing_result(self, file_id: str, result: dict) -> bool:
        """update image processing result"""
        self.cursor.execute("""
            UPDATE ai_img_speech_recognition
            SET converted_text = %s, model_used = %s,
                processing_time = %s, token_consumed = %s
            WHERE file_id = %s
        """, (
            result["converted_text"],
            result["model_used"],
            result["processing_time"],
            result["token_consumed"],
            file_id
        ))
        return True

    def close(self):
        """close database connection"""
        self.cursor.close()
        self.conn.close()
