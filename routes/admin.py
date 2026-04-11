"""Chức năng quản trị: doanh thu, quản lý người dùng."""
from datetime import datetime
from flask import render_template, session, redirect, url_for

from db import get_db_connection
from decorators import login_required


@login_required
def revenue():
    if session.get('role') != 'admin':
        return "Access Denied", 403
        
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT license_plate, time_in, time_out, 'Unknown' as is_monthly
        FROM parking_logs ORDER BY id DESC
    """)
    admin_revenue = cursor.fetchall()
    
    cursor.execute("SELECT amount, note, created_at FROM revenue_logs ORDER BY id DESC")
    admin_monthly = cursor.fetchall()
    
    cursor.execute("SELECT SUM(amount) FROM revenue_logs")
    total_res = cursor.fetchone()[0]
    total_revenue = total_res if total_res else 0
    
    cursor.close()
    conn.close()
    return render_template('revenue.html', admin_revenue=admin_revenue, admin_monthly=admin_monthly, total_revenue=total_revenue)


@login_required
def manage_users():
    if session.get('role') != 'admin':
        return "Access Denied", 403
    conn = get_db_connection()
    cursor = conn.cursor()

    query = """
        SELECT u.id, u.username, u.full_name, u.phone, u.address, u.license_plate, 
               ISNULL(m.fee_due, 0), ISNULL(m.is_active, 0),
               (SELECT COUNT(*) FROM parking_logs p WHERE p.license_plate = u.license_plate AND p.time_out IS NULL) as is_parking,
               m.expiry_date
        FROM users u 
        LEFT JOIN monthly_tickets m ON u.id = m.user_id
        WHERE u.role = 'user' ORDER BY u.id DESC
    """
    cursor.execute(query)
    users_list = cursor.fetchall()
    
    processed_users = []
    now = datetime.now()
    
    for u in users_list:
        user_dict = {
            'id': u[0],
            'username': u[1],
            'full_name': u[2],
            'phone': u[3],
            'address': u[4],
            'plate_number': u[5],
            'fee_due': u[6],
            'is_monthly': u[7],
            'is_parking': u[8],
            'expiry_str': '',
            'is_expired': False
        }
        
        if u[7] == 1: 
            exp_date = u[9]
            if isinstance(exp_date, str):
                try: exp_date = datetime.strptime(exp_date, "%Y-%m-%d %H:%M:%S")
                except: exp_date = None
                
            if exp_date:
                user_dict['expiry_str'] = exp_date.strftime('%d/%m/%Y')
                if exp_date < now:
                    user_dict['is_expired'] = True
            else:
                user_dict['expiry_str'] = "Chưa rõ"
                user_dict['is_expired'] = True
                
        processed_users.append(user_dict)
        
    cursor.close()
    conn.close()
    return render_template('manage.html', users=processed_users)


@login_required
def delete_user(user_id):
    if session.get('role') == 'admin':
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM users WHERE id = ?", (user_id,))
        conn.commit()
        cursor.close()
        conn.close()
    return redirect(url_for('manage_users'))


def init_routes(app):
    app.add_url_rule('/revenue', 'revenue', revenue)
    app.add_url_rule('/manage', 'manage_users', manage_users)
    app.add_url_rule('/delete_user/<int:user_id>', 'delete_user', delete_user)