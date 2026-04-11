"""Camera and license plate scanning."""
import base64
from datetime import datetime

import cv2
import numpy as np
from flask import jsonify, render_template, request, session

from config import MAX_CAPACITY, YOLO_WEIGHTS
from db import get_db_connection
from decorators import login_required
from plate_recognizer import PlateRecognizer


recognizer = PlateRecognizer(YOLO_WEIGHTS)


def _is_admin():
    return session.get('role') == 'admin'


@login_required
def scan_page():
    if not _is_admin():
        return "Access Denied", 403
    return render_template('scan.html')


@login_required
def scan_plate():
    if not _is_admin():
        return jsonify({"success": False, "message": "No Permission"})

    data = request.get_json(silent=True) or {}
    images_data = data.get('images', [])
    plate_to_save = data.get('plate_to_save')

    conn = get_db_connection()
    cursor = conn.cursor()
    results = []

    try:
        if plate_to_save:
            plate_text = plate_to_save
            current_time = datetime.now()

            cursor.execute(
                "SELECT id FROM parking_logs WHERE license_plate = ? AND time_out IS NULL",
                (plate_text,)
            )
            record = cursor.fetchone()

            if record:
                cursor.execute(
                    "UPDATE parking_logs SET time_out = ? WHERE id = ?",
                    (current_time, record[0])
                )

                cursor.execute("""
                    SELECT m.is_active, m.expiry_date
                    FROM monthly_tickets m
                    JOIN users u ON m.user_id = u.id
                    WHERE u.license_plate = ?
                """, (plate_text,))
                ticket_record = cursor.fetchone()

                if ticket_record and ticket_record[0] == 1:
                    expiry_date = ticket_record[1]
                    if isinstance(expiry_date, str):
                        try:
                            expiry_date = datetime.strptime(expiry_date, "%Y-%m-%d %H:%M:%S")
                        except ValueError:
                            expiry_date = None

                    if expiry_date and expiry_date > current_time:
                        action = "Check-out (Vé tháng - 0đ)"
                    else:
                        cursor.execute(
                            "INSERT INTO revenue_logs (amount, note, created_at) VALUES (?, ?, ?)",
                            (10000, f"Thu vé ngày (Vé tháng hết hạn): {plate_text}", current_time)
                        )
                        action = "Check-out (Vé tháng hết hạn - Thu 10k)"
                else:
                    cursor.execute(
                        "INSERT INTO revenue_logs (amount, note, created_at) VALUES (?, ?, ?)",
                        (10000, f"Thu vé ngày xe: {plate_text}", current_time)
                    )
                    action = "Check-out (Vé ngày - Thu 10k)"

                results.append({
                    "success": True,
                    "plate": plate_text,
                    "action": action,
                    "time": current_time.isoformat()
                })
            else:
                cursor.execute("SELECT COUNT(*) FROM parking_logs WHERE time_out IS NULL")
                active_count = cursor.fetchone()[0]

                if active_count >= MAX_CAPACITY:
                    results.append({
                        "success": False,
                        "plate": plate_text,
                        "message": "Bãi đã đầy! Không thể vào."
                    })
                else:
                    cursor.execute(
                        "INSERT INTO parking_logs (license_plate, time_in) VALUES (?, ?)",
                        (plate_text, current_time)
                    )
                    results.append({
                        "success": True,
                        "plate": plate_text,
                        "action": "Check-in",
                        "time": current_time.isoformat()
                    })

            conn.commit()
            return jsonify({"success": True, "results": results})

        for img_base64 in images_data:
            try:
                encoded_data = img_base64.split(',', 1)[1]
                nparr = np.frombuffer(base64.b64decode(encoded_data), np.uint8)
                img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
                plates = recognizer.process_image(img)

                if not plates or plates[0]['status'] != 'SUCCESS':
                    results.append({
                        "success": False,
                        "message": "Không thấy biển số rõ ràng",
                        "is_preview": True
                    })
                    continue

                plate_text = plates[0]['text']
                cursor.execute(
                    "SELECT id FROM parking_logs WHERE license_plate = ? AND time_out IS NULL",
                    (plate_text,)
                )

                if cursor.fetchone():
                    cursor.execute("""
                        SELECT m.is_active, m.expiry_date
                        FROM monthly_tickets m
                        JOIN users u ON m.user_id = u.id
                        WHERE u.license_plate = ?
                    """, (plate_text,))
                    ticket_record = cursor.fetchone()

                    if ticket_record and ticket_record[0] == 1:
                        expiry_date = ticket_record[1]
                        if isinstance(expiry_date, str):
                            try:
                                expiry_date = datetime.strptime(expiry_date, "%Y-%m-%d %H:%M:%S")
                            except ValueError:
                                expiry_date = None

                        if expiry_date and expiry_date > datetime.now():
                            predicted_action = "Check-out (Vé tháng)"
                        else:
                            predicted_action = "Check-out (Vé tháng Hết hạn - Thu 10.000đ)"
                    else:
                        predicted_action = "Check-out (Thu 10.000đ)"
                else:
                    cursor.execute("SELECT COUNT(*) FROM parking_logs WHERE time_out IS NULL")
                    if cursor.fetchone()[0] >= MAX_CAPACITY:
                        predicted_action = "Bãi đầy! Không thể Check-in"
                    else:
                        predicted_action = "Check-in (Vào bãi)"

                results.append({
                    "success": True,
                    "plate": plate_text,
                    "is_preview": True,
                    "predicted_action": predicted_action
                })
            except Exception:
                results.append({
                    "success": False,
                    "message": "Lỗi xử lý ảnh",
                    "is_preview": True
                })

        conn.commit()
        return jsonify({"success": True, "results": results})
    finally:
        cursor.close()
        conn.close()


def init_routes(app):
    app.add_url_rule('/scan_page', 'scan_page', scan_page)
    app.add_url_rule('/scan', 'scan', scan_plate, methods=['POST'])
