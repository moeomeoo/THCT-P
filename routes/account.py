"""Hồ sơ cá nhân, mua/gia hạn vé tháng, thanh toán cước của người dùng."""
import re
from datetime import datetime, timedelta
from flask import request, render_template, session, redirect, url_for
from werkzeug.security import generate_password_hash

from db import get_db_connection
from decorators import login_required


@login_required
def profile():
    success = None
    error = None
    username = session['username']
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Lấy user_id để xử lý bảng monthly_tickets
    cursor.execute("SELECT id FROM users WHERE username = ?", (username,))
    user_id_row = cursor.fetchone()
    user_id = user_id_row[0] if user_id_row else None
    
    if request.method == 'POST' and user_id:
        action = request.form.get('action')
        
        if action == 'update_profile':
            full_name = request.form.get('full_name')
            phone = request.form.get('phone')
            address = request.form.get('address')
            new_password = request.form.get('new_password')
            cursor.execute("UPDATE users SET full_name = ?, phone = ?, address = ? WHERE username = ?", (full_name, phone, address, username))
            if new_password:
                cursor.execute("UPDATE users SET password = ? WHERE username = ?", (generate_password_hash(new_password), username))
            conn.commit()
            success = "Cập nhật hồ sơ thành công!"
            
        elif action == 'buy_monthly':
            # Loại bỏ khoảng trắng thừa, dấu gạch ngang, dấu chấm và viết hoa toàn bộ
            raw_plate = request.form.get('plate_number').strip().upper()
            plate_number = raw_plate.replace("-", "").replace(".", "")
            
            # Kiểm tra định dạng: 2 số đầu + 1 chữ in hoa + 4 đến 6 số cuối (tổng 7-9 ký tự)
            if not re.match(r'^[0-9]{2}[A-Z][0-9]{4,6}$', plate_number):
                error = "Biển số không hợp lệ! Vui lòng nhập đúng (Ví dụ: 29A12345, 29A123456)."
            else:
                cursor.execute("SELECT id FROM users WHERE license_plate = ? AND username != ?", (plate_number, username))
                if cursor.fetchone():
                    error = "Biển số này đã được tài khoản khác đăng ký!"
                else:
                    expiry = (datetime.now() + timedelta(days=30)).replace(microsecond=0)
                    
                    # 1. Cập nhật biển số vào users 
                    cursor.execute("UPDATE users SET license_plate = ? WHERE username = ?", (plate_number, username))
                    
                    # 2. Tạo hoặc Cập nhật vé tháng
                    cursor.execute("SELECT id FROM monthly_tickets WHERE user_id = ?", (user_id,))
                    if cursor.fetchone():
                        cursor.execute("UPDATE monthly_tickets SET is_active = 1, fee_due = fee_due + 150000, expiry_date = ? WHERE user_id = ?", (expiry, user_id))
                    else:
                        cursor.execute("INSERT INTO monthly_tickets (user_id, is_active, expiry_date, fee_due) VALUES (?, 1, ?, 150000)", (user_id, expiry))
                    
                    conn.commit()
                    success = f"Đăng ký vé tháng cho biển {plate_number} thành công! Hạn dùng 30 ngày."
                
        elif action == 'renew_monthly':
            cursor.execute("SELECT expiry_date FROM monthly_tickets WHERE user_id = ?", (user_id,))
            res = cursor.fetchone()
            curr_exp = res[0] if res else None
            
            if isinstance(curr_exp, str):
                try: curr_exp = datetime.strptime(curr_exp, "%Y-%m-%d %H:%M:%S")
                except: curr_exp = None
            
            now = datetime.now()
            if curr_exp and curr_exp > now:
                new_exp = (curr_exp + timedelta(days=30)).replace(microsecond=0)
            else:
                new_exp = (now + timedelta(days=30)).replace(microsecond=0)
                
            cursor.execute("UPDATE monthly_tickets SET is_active = 1, fee_due = fee_due + 150000, expiry_date = ? WHERE user_id = ?", (new_exp, user_id))
            conn.commit()
            success = "Gia hạn vé tháng thành công! Hạn dùng đã được cộng thêm 30 ngày."

    # Gom dữ liệu từ 2 bảng để đẩy ra file HTML
    cursor.execute("""
        SELECT u.full_name, u.address, u.phone, ISNULL(m.is_active, 0), u.license_plate, ISNULL(m.fee_due, 0), m.expiry_date 
        FROM users u 
        LEFT JOIN monthly_tickets m ON u.id = m.user_id 
        WHERE u.username = ?
    """, (username,))
    user_data = cursor.fetchone()
    
    expiry_str = "Chưa cập nhật"
    is_expired = False
    
    if user_data and user_data[3] == 1:
        expiry_date = user_data[6]
        if expiry_date:
            if isinstance(expiry_date, str):
                try: expiry_obj = datetime.strptime(expiry_date, "%Y-%m-%d %H:%M:%S")
                except ValueError: expiry_obj = datetime.now()
            else:
                expiry_obj = expiry_date
                
            expiry_str = expiry_obj.strftime('%d/%m/%Y %H:%M')
            if expiry_obj < datetime.now():
                is_expired = True
        else:
            is_expired = True

    cursor.close()
    conn.close()
    return render_template('profile.html', user_data=user_data, username=username, success=success, error=error, is_expired=is_expired, expiry_str=expiry_str)


@login_required
def user_pay():
    if session.get('role') == 'user':
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT m.fee_due, u.username, u.license_plate, m.user_id 
            FROM users u 
            JOIN monthly_tickets m ON u.id = m.user_id 
            WHERE u.username = ?
        """, (session['username'],))
        user = cursor.fetchone()
        
        if user and user[0] > 0:
            amount = user[0]
            current_time = datetime.now().replace(microsecond=0)
            plate = user[2] if user[2] else "Không rõ"
            note = f"Tài khoản {user[1]} thanh toán cước vé tháng cho xe: {plate}"
            user_id = user[3]
            
            cursor.execute("INSERT INTO revenue_logs (amount, note, created_at) VALUES (?, ?, ?)", (amount, note, current_time))
            cursor.execute("UPDATE monthly_tickets SET fee_due = 0 WHERE user_id = ?", (user_id,))
            conn.commit()
            
        cursor.close()
        conn.close()
    return redirect(url_for('profile'))


def init_routes(app):
    app.add_url_rule('/profile', 'profile', profile, methods=['GET', 'POST'])
    app.add_url_rule('/user_pay', 'user_pay', user_pay, methods=['POST'])