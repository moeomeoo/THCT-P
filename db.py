"""Kết nối SQL Server và khởi tạo dữ liệu mặc định."""
import pyodbc
from werkzeug.security import generate_password_hash

from config import DB_DRIVER, DB_SERVER, DB_NAME, DB_USER, DB_PASSWORD


# Hàm kết nối db
def get_db_connection():
    conn_str = f"DRIVER={{{DB_DRIVER}}};SERVER={DB_SERVER};DATABASE={DB_NAME};"
    if 'ODBC Driver' in DB_DRIVER:  # driver 17/18 mới cần dòng này, driver cũ có sẵn trong Windows thì không
        conn_str += "TrustServerCertificate=yes;"
    if DB_USER:
        conn_str += f"UID={DB_USER};PWD={{{DB_PASSWORD}}};"
    else:
        conn_str += "Trusted_Connection=yes;"
    return pyodbc.connect(conn_str)


def init_default_admin():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM users WHERE username = 'admin'")
        if not cursor.fetchone():
            hashed_pw = generate_password_hash('1') # Mật khẩu mặc định là 1
            # Tạo Admin
            cursor.execute(
                "INSERT INTO users (username, password, role, full_name) VALUES (?, ?, 'admin', ?)", 
                ('admin', hashed_pw, 'Quản trị viên')
            )
            conn.commit()
        cursor.close()
        conn.close()
    except Exception as e:
        print(f"Lỗi khởi tạo Admin: {e}")