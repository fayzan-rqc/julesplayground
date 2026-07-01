import sqlite3
import os

DB_FILE = 'parking.db'

def init_db():
    if os.path.exists(DB_FILE):
        os.remove(DB_FILE)

    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()

    # Create slots table
    cursor.execute('''
        CREATE TABLE slots (
            id TEXT PRIMARY KEY,
            department TEXT NOT NULL
        )
    ''')

    # Create bookings table
    cursor.execute('''
        CREATE TABLE bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            slot_id TEXT NOT NULL,
            name TEXT NOT NULL,
            department TEXT NOT NULL,
            duration TEXT NOT NULL, -- FULL, AM, PM
            date TEXT NOT NULL,
            FOREIGN KEY (slot_id) REFERENCES slots (id)
        )
    ''')

    # Create profiles table
    cursor.execute('''
        CREATE TABLE profiles (
            name TEXT PRIMARY KEY,
            license_plate TEXT,
            hierarchy TEXT
        )
    ''')

    # Initial slots data
    # QA priority: 17, 18, 19, 20 (4 slots)
    # ITSM priority: 84, 85, 86 (3 slots)
    slots = [
        ('17', 'QA'),
        ('18', 'QA'),
        ('19', 'QA'),
        ('20', 'QA'),
        ('84', 'ITSM'),
        ('85', 'ITSM'),
        ('86', 'ITSM')
    ]

    cursor.executemany('INSERT INTO slots (id, department) VALUES (?, ?)', slots)

    conn.commit()
    conn.close()
    print(f"Database {DB_FILE} initialized successfully.")

if __name__ == '__main__':
    init_db()
