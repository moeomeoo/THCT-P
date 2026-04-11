"""Trang chủ (thống kê) và lịch sử đỗ xe."""
from datetime import datetime, timedelta
from flask import render_template, session

from config import MAX_CAPACITY
from db import get_db_connection
from decorators import login_required


@login_required
def index():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT COUNT(*) FROM parking_logs WHERE time_out IS NULL")
    count = cursor.fetchone()[0]
    
    daily_in = 0
    daily_out = 0
    daily_revenue = 0
    fee_due = 0
    is_vip = 0
    
    role = session.get('role')
    
    if role == 'admin':
        day_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        day_end = day_start + timedelta(days=1)
        
        cursor.execute("SELECT COUNT(*) FROM parking_logs WHERE time_in >= ? AND time_in < ?", (day_start, day_end))
        daily_in = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM parking_logs WHERE time_out >= ? AND time_out < ?", (day_start, day_end))
        daily_out = cursor.fetchone()[0]
        
        cursor.execute("SELECT SUM(amount) FROM revenue_logs WHERE created_at >= ? AND created_at < ?", (day_start, day_end))
        rev_result = cursor.fetchone()[0]
        daily_revenue = rev_result if rev_result else 0
        
    elif role == 'user':
        cursor.execute("""
            SELECT m.fee_due, m.is_active 
            FROM users u 
            LEFT JOIN monthly_tickets m ON u.id = m.user_id 
            WHERE u.username = ?
        """, (session.get('username'),))
        result = cursor.fetchone()
        if result:
            fee_due = result[0] if result[0] else 0
            is_vip = result[1] if result[1] else 0
            
    cursor.close()
    conn.close()
    
    return render_template('index.html', 
                           username=session.get('username'), 
                           role=role, 
                           active_count=count, 
                           max_capacity=MAX_CAPACITY, 
                           fee_due=fee_due, 
                           is_vip=is_vip,
                           daily_in=daily_in,
                           daily_out=daily_out,
                           daily_revenue=daily_revenue)


@login_required
def history_page():
    conn = get_db_connection()
    cursor = conn.cursor()
    if session.get('role') == 'admin':
        cursor.execute("SELECT license_plate, time_in, time_out FROM parking_logs ORDER BY id DESC")
    else:
        cursor.execute("SELECT license_plate FROM users WHERE username = ?", (session['username'],))
        plate_res = cursor.fetchone()
        user_plate = plate_res[0] if plate_res and plate_res[0] else "KHONG_CO_BIEN_SO"
        cursor.execute("SELECT license_plate, time_in, time_out FROM parking_logs WHERE license_plate = ? ORDER BY id DESC", (user_plate,))
    logs = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('history.html', logs=logs, role=session.get('role'))


def init_routes(app):
    app.add_url_rule('/', 'index', index)
    app.add_url_rule('/history', 'history_page', history_page)