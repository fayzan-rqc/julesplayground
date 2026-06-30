import json
import os
import fcntl
import tempfile
from datetime import datetime
from flask import Flask, jsonify, request

app = Flask(__name__, static_folder='static', static_url_path='')

DATA_FILE = 'bookings.json'

def load_data():
    if not os.path.exists(DATA_FILE):
        return {
            "date": "",
            "slots": {
                "84": {"department": "ITSM", "booked_by": None, "booked_dept": None},
                "85": {"department": "ITSM", "booked_by": None, "booked_dept": None},
                "86": {"department": "ITSM", "booked_by": None, "booked_dept": None},
                "17": {"department": "ITSM", "booked_by": None, "booked_dept": None},
                "18": {"department": "QA", "booked_by": None, "booked_dept": None},
                "19": {"department": "QA", "booked_by": None, "booked_dept": None},
                "20": {"department": "QA", "booked_by": None, "booked_dept": None}
            }
        }
    with open(DATA_FILE, 'r') as f:
        return json.load(f)

def save_data(data):
    # Use a temporary file and rename for atomic write
    fd = open(DATA_FILE, 'r+')
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        with tempfile.NamedTemporaryFile('w', dir=os.path.dirname(DATA_FILE), delete=False) as tf:
            json.dump(data, tf, indent=4)
            temp_name = tf.name
        os.replace(temp_name, DATA_FILE)
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        fd.close()

def get_current_date():
    return datetime.now().strftime('%Y-%m-%d')

def reset_if_new_day(data):
    current_date = get_current_date()
    if data['date'] != current_date:
        data['date'] = current_date
        for slot in data['slots'].values():
            slot['booked_by'] = None
            slot['booked_dept'] = None
        save_data(data)
    return data

@app.route('/api/status', methods=['GET'])
def status():
    data = load_data()
    data = reset_if_new_day(data)
    return jsonify(data)

@app.route('/api/book', methods=['POST'])
def book():
    data = load_data()
    data = reset_if_new_day(data)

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

    if not name or not dept:
        return jsonify({"error": "Name and department are required."}), 400

    if dept not in ['ITSM', 'QA']:
        return jsonify({"error": "Invalid department."}), 400

    slots = data['slots']

    # Check if already booked
    for slot_id, info in slots.items():
        if info['booked_by'] == name:
            return jsonify({"error": f"You have already booked slot {slot_id}."}), 400

    # Priority logic
    # Try to find an available slot in their own department priority
    available_priority_slots = [s_id for s_id, info in slots.items() if info['department'] == dept and info['booked_by'] is None]

    if available_priority_slots:
        target_slot = available_priority_slots[0]
    else:
        # Try to find any available slot in the other department
        available_other_slots = [s_id for s_id, info in slots.items() if info['department'] != dept and info['booked_by'] is None]
        if available_other_slots:
            target_slot = available_other_slots[0]
        else:
            return jsonify({"error": "No parking spaces available."}), 400

    slots[target_slot]['booked_by'] = name
    slots[target_slot]['booked_dept'] = dept
    save_data(data)

    return jsonify({"message": f"Successfully booked slot {target_slot}", "slot": target_slot})

@app.route('/')
def index():
    return app.send_static_file('index.html')

if __name__ == '__main__':
    app.run(debug=True, port=5000)
