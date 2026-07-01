import sqlite3
import os
import re
from datetime import datetime
from flask import Flask, jsonify, request

app = Flask(__name__, static_folder='static', static_url_path='')

DB_FILE = 'parking.db'

def get_db_connection():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def get_current_date():
    return datetime.now().strftime('%Y-%m-%d')

@app.route('/api/status', methods=['GET'])
def status():
    conn = get_db_connection()
    current_date = get_current_date()

    # Get all slots
    slots = conn.execute('SELECT * FROM slots').fetchall()

    # Get all bookings for today
    bookings = conn.execute('SELECT * FROM bookings WHERE date = ?', (current_date,)).fetchall()
    conn.close()

    slots_data = {}
    for slot in slots:
        slots_data[slot['id']] = {
            "priority": slot['department'],
            "bookings": []
        }

    for booking in bookings:
        slots_data[booking['slot_id']]['bookings'].append({
            "name": booking['name'],
            "department": booking['department'],
            "duration": booking['duration']
        })

    # Summary logic
    # Total slots = 7 (84, 85, 86, 17, 18, 19, 20)
    # Booked slots count (a slot is booked if it has at least one booking)
    booked_slots_count = sum(1 for s in slots_data.values() if s['bookings'])
    available_slots_count = len(slots_data) - booked_slots_count

    # Dept Summary:
    # ITSM priority: 84, 85, 86 (3 slots)
    # QA priority: 17, 18, 19, 20 (4 slots)
    itsm_priority_ids = ['84', '85', '86']
    qa_priority_ids = ['17', '18', '19', '20']

    itsm_booked = sum(1 for s_id in itsm_priority_ids if slots_data[s_id]['bookings'])
    qa_booked = sum(1 for s_id in qa_priority_ids if slots_data[s_id]['bookings'])

    return jsonify({
        "date": current_date,
        "slots": slots_data,
        "summary": {
            "available": available_slots_count,
            "booked": booked_slots_count,
            "itsm": {
                "total": len(itsm_priority_ids),
                "booked": itsm_booked,
                "left": len(itsm_priority_ids) - itsm_booked
            },
            "qa": {
                "total": len(qa_priority_ids),
                "booked": qa_booked,
                "left": len(qa_priority_ids) - qa_booked
            }
        }
    })

@app.route('/api/book', methods=['POST'])
def book():
    now = datetime.now()
    # Check weekday (0=Monday, 6=Sunday)
    if now.weekday() >= 5:
        return jsonify({"error": "Booking is only open on weekdays."}), 400

    # Check time (6 AM to 5 PM)
    if now.hour < 6 or now.hour >= 17:
        return jsonify({"error": "Booking is open only from 6 AM to 5 PM."}), 400

    req_data = request.json
    name = req_data.get('name')
    dept = req_data.get('department')
    duration = req_data.get('duration', 'FULL') # FULL, AM, PM

    if not name or not dept:
        return jsonify({"error": "Name and department are required."}), 400

    # Validation: Only alphabets, max 15 chars
    if not re.match(r'^[a-zA-Z\s]+$', name):
        return jsonify({"error": "Name must only contain alphabets."}), 400
    if len(name) > 15:
        return jsonify({"error": "Name must be maximum 15 characters."}), 400

    if dept not in ['ITSM', 'QA', 'TRAINING']:
        return jsonify({"error": "Invalid department."}), 400

    if duration not in ['FULL', 'AM', 'PM']:
        return jsonify({"error": "Invalid duration."}), 400

    conn = get_db_connection()
    current_date = get_current_date()

    # Check if user already has a booking today (simplified: one booking per user per day)
    existing_user_booking = conn.execute(
        'SELECT * FROM bookings WHERE name = ? AND date = ?',
        (name, current_date)
    ).fetchone()
    if existing_user_booking:
        conn.close()
        return jsonify({"error": f"You have already booked slot {existing_user_booking['slot_id']} today."}), 400

    # Priority logic
    itsm_priority_ids = ['84', '85', '86']
    qa_priority_ids = ['17', '18', '19', '20']
    all_slots = itsm_priority_ids + qa_priority_ids

    # Find available slots for the given duration
    def is_slot_available(slot_id, requested_duration):
        bookings = conn.execute(
            'SELECT duration FROM bookings WHERE slot_id = ? AND date = ?',
            (slot_id, current_date)
        ).fetchall()

        if not bookings:
            return True

        booked_durations = [b['duration'] for b in bookings]
        if 'FULL' in booked_durations:
            return False

        if requested_duration == 'FULL':
            return len(booked_durations) == 0

        if requested_duration == 'AM':
            return 'AM' not in booked_durations

        if requested_duration == 'PM':
            return 'PM' not in booked_durations

        return False

    target_slot = None

    if dept == 'TRAINING':
        # TRAINING can take any available slot (overrides priority)
        for s_id in all_slots:
            if is_slot_available(s_id, duration):
                target_slot = s_id
                break
    elif dept == 'ITSM':
        # Try ITSM priority slots first
        for s_id in itsm_priority_ids:
            if is_slot_available(s_id, duration):
                target_slot = s_id
                break
        # Then try QA slots (spillover)
        if not target_slot:
            for s_id in qa_priority_ids:
                if is_slot_available(s_id, duration):
                    target_slot = s_id
                    break
    elif dept == 'QA':
        # Try QA priority slots first
        for s_id in qa_priority_ids:
            if is_slot_available(s_id, duration):
                target_slot = s_id
                break
        # QA doesn't explicitly spillover to ITSM in the BRD/UI hint,
        # but the original logic allowed it.
        # The UI hint says "ITSM capacity spills to QA".
        # Let's keep QA restricted to QA slots unless we want to allow full flexibility.
        # Actually, let's allow it if we want to maximize utilization,
        # but strictly follow "ITSM capacity spills to QA".
        # For now, let's just stick to QA slots for QA.

    if not target_slot:
        conn.close()
        return jsonify({"error": "No parking spaces available for the selected duration."}), 400

    conn.execute(
        'INSERT INTO bookings (slot_id, name, department, duration, date) VALUES (?, ?, ?, ?, ?)',
        (target_slot, name, dept, duration, current_date)
    )
    conn.commit()
    conn.close()

    return jsonify({"message": f"Successfully booked slot {target_slot}", "slot": target_slot})

@app.route('/api/profile', methods=['GET'])
def get_profile():
    name = request.args.get('name')
    if not name:
        return jsonify({"error": "Name is required"}), 400

    # Validation: Only alphabets, max 15 chars
    if not re.match(r'^[a-zA-Z\s]+$', name):
        return jsonify({"error": "Name must only contain alphabets."}), 400
    if len(name) > 15:
        return jsonify({"error": "Name must be maximum 15 characters."}), 400

    conn = get_db_connection()
    profile = conn.execute('SELECT * FROM profiles WHERE name = ?', (name,)).fetchone()
    conn.close()

    if profile:
        return jsonify({
            "name": profile['name'],
            "license_plate": profile['license_plate'],
            "hierarchy": profile['hierarchy']
        })
    else:
        return jsonify({"name": name, "license_plate": "", "hierarchy": "lead"}) # Default lead as per prototype

@app.route('/api/profile', methods=['POST'])
def save_profile():
    req_data = request.json
    name = req_data.get('name')
    license_plate = req_data.get('license_plate')
    hierarchy = req_data.get('hierarchy')

    if not name:
        return jsonify({"error": "Name is required"}), 400

    conn = get_db_connection()
    conn.execute('''
        INSERT OR REPLACE INTO profiles (name, license_plate, hierarchy)
        VALUES (?, ?, ?)
    ''', (name, license_plate, hierarchy))
    conn.commit()
    conn.close()

    return jsonify({"message": "Profile saved successfully"})

@app.route('/api/my-bookings', methods=['GET'])
def my_bookings():
    name = request.args.get('name')
    if not name:
        return jsonify([])

    conn = get_db_connection()
    bookings = conn.execute(
        'SELECT * FROM bookings WHERE name = ? ORDER BY date DESC',
        (name,)
    ).fetchall()
    conn.close()

    result = []
    for b in bookings:
        result.append({
            "id": b['id'],
            "slot_id": b['slot_id'],
            "department": b['department'],
            "duration": b['duration'],
            "date": b['date']
        })

    return jsonify(result)

@app.route('/api/bookings/<int:booking_id>', methods=['DELETE'])
def cancel_booking(booking_id):
    conn = get_db_connection()
    conn.execute('DELETE FROM bookings WHERE id = ?', (booking_id,))
    conn.commit()
    conn.close()
    return jsonify({"message": "Booking cancelled successfully"})

@app.route('/')
def index():
    return app.send_static_file('index.html')

if __name__ == '__main__':
    app.run(debug=True, port=5000)
