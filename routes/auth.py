"""Đăng ký, đăng nhập, đăng xuất."""
from flask import request, render_template, session, redirect, url_for
from werkzeug.security import generate_password_hash, check_password_hash

from db import get_db_connection


def register():
    error = None
    success = None
    if request.method == 'POST':
        username = request.form.get('username').strip()
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')

        if password != confirm_password:
            error = "Mật khẩu nhập lại không khớp!"
        else:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT id FROM users WHERE username = ?", (username,))
            if cursor.fetchone():
                error = "Tên đăng nhập đã tồn tại! Vui lòng chọn tên khác."
            else:
                hashed_pw = generate_password_hash(password)
                cursor.execute("INSERT INTO users (username, password) VALUES (?, ?)", (username, hashed_pw))
                conn.commit()
                success = "Đăng ký thành công! Bạn có thể đăng nhập."
            cursor.close()
            conn.close()
    return render_template('register.html', error=error, success=success)


def login():
    error = None
    if request.method == 'POST':
        username = request.form.get('username').strip()
        password = request.form.get('password')
        
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT password, role FROM users WHERE username = ?", (username,))
        user = cursor.fetchone()
        cursor.close()
        conn.close()
        
        if user and check_password_hash(user[0], password):
            session.permanent = True
            session['logged_in'] = True
            session['username'] = username
            session['role'] = user[1]
            return redirect(url_for('index'))
        else:
            error = 'Sai tên đăng nhập hoặc mật khẩu!'
    return render_template('login.html', error=error)


def logout():
    session.clear()
    return redirect(url_for('login'))


def init_routes(app):
    app.add_url_rule('/register', 'register', register, methods=['GET', 'POST'])
    app.add_url_rule('/login', 'login', login, methods=['GET', 'POST'])
    app.add_url_rule('/logout', 'logout', logout)