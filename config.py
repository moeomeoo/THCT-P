"""Cấu hình chung của hệ thống."""
import os
import secrets
from pathlib import Path

MAX_CAPACITY = 50
YOLO_WEIGHTS = 'best.pt'

# Cấu hình kết nối SQL Server (có thể đổi bằng biến môi trường, không cần sửa code)
DB_DRIVER = os.getenv('DB_DRIVER', 'ODBC Driver 18 for SQL Server')
DB_SERVER = os.getenv('DB_SERVER', 'localhost')
DB_NAME = os.getenv('DB_NAME', 'parking')
DB_USER = os.getenv('DB_USER', '')          # để trống = dùng Windows Authentication
DB_PASSWORD = os.getenv('DB_PASSWORD', '')


def _load_secret_key():
    """Khóa bí mật của Flask (dùng ký cookie đăng nhập).

    Thứ tự ưu tiên: biến môi trường SECRET_KEY -> file .secret_key (tự sinh ở lần chạy đầu).
    Nhớ thêm .secret_key vào .gitignore để không đẩy lên GitHub.
    """
    key = os.getenv('SECRET_KEY')
    if key:
        return key
    path = Path(__file__).resolve().parent / '.secret_key'
    if path.exists():
        key = path.read_text(encoding='utf-8').strip()
        if key:
            return key
    key = secrets.token_hex(32)
    path.write_text(key, encoding='utf-8')
    return key


SECRET_KEY = _load_secret_key()