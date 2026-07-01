import unittest
import json
import os
import sqlite3
from datetime import datetime
from app import app, DB_FILE
from unittest.mock import patch

class ParkingTest(unittest.TestCase):
    def setUp(self):
        self.app = app.test_client()
        # Initialize test database
        if os.path.exists(DB_FILE):
            os.remove(DB_FILE)

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute('CREATE TABLE slots (id TEXT PRIMARY KEY, department TEXT NOT NULL)')
        cursor.execute('''
            CREATE TABLE bookings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                slot_id TEXT NOT NULL,
                name TEXT NOT NULL,
                department TEXT NOT NULL,
                duration TEXT NOT NULL,
                date TEXT NOT NULL
            )
        ''')
        slots = [
            ('84', 'ITSM'), ('85', 'ITSM'), ('86', 'ITSM'), ('17', 'ITSM'),
            ('18', 'QA'), ('19', 'QA'), ('20', 'QA')
        ]
        cursor.executemany('INSERT INTO slots (id, department) VALUES (?, ?)', slots)
        conn.commit()
        conn.close()

    def test_priority_itsm(self):
        # ITSM should get 84, 85, 86
        names = ['ITSMA', 'ITSMB', 'ITSMC']
        for name in names:
            response = self.app.post('/api/book',
                                     json={'name': name, 'department': 'ITSM', 'duration': 'FULL'})
            self.assertEqual(response.status_code, 200)
            data = json.loads(response.data)
            self.assertIn(data['slot'], ["84", "85", "86"])

    def test_priority_qa(self):
        # QA should get 17, 18, 19, 20
        names = ['QAA', 'QAB', 'QAC', 'QAD']
        for name in names:
            response = self.app.post('/api/book',
                                     json={'name': name, 'department': 'QA', 'duration': 'FULL'})
            self.assertEqual(response.status_code, 200)
            data = json.loads(response.data)
            self.assertIn(data['slot'], ["17", "18", "19", "20"])

    def test_itsm_spillover_to_qa(self):
        # Book all ITSM priority slots
        names = ['ITSMSPILLA', 'ITSMSPILLB', 'ITSMSPILLC']
        for name in names:
            self.app.post('/api/book', json={'name': name, 'department': 'ITSM', 'duration': 'FULL'})

        # Next ITSM booking should take a QA slot
        response = self.app.post('/api/book', json={'name': 'ITSMSPILLover', 'department': 'ITSM', 'duration': 'FULL'})
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertIn(data['slot'], ["17", "18", "19", "20"])

    def test_training_override(self):
        # TRAINING can take any slot, should take first available (84)
        response = self.app.post('/api/book', json={'name': 'Trainer', 'department': 'TRAINING', 'duration': 'FULL'})
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertEqual(data['slot'], "84")

    def test_am_pm_overlap(self):
        # Alice books AM on slot 84
        self.app.post('/api/book', json={'name': 'Alice', 'department': 'ITSM', 'duration': 'AM'})
        # Bob should be able to book PM on slot 84
        response = self.app.post('/api/book', json={'name': 'Bob', 'department': 'ITSM', 'duration': 'PM'})
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertEqual(data['slot'], "84")

    def test_cancellation(self):
        # Book a slot
        self.app.post('/api/book', json={'name': 'CancelUser', 'department': 'ITSM', 'duration': 'FULL'})
        # Get ID
        response = self.app.get('/api/my-bookings?name=CancelUser')
        booking_id = json.loads(response.data)[0]['id']

        # Cancel it
        response = self.app.delete(f'/api/bookings/{booking_id}')
        self.assertEqual(response.status_code, 200)

        # Verify it's gone
        response = self.app.get('/api/my-bookings?name=CancelUser')
        self.assertEqual(len(json.loads(response.data)), 0)

    def test_name_validation_alphabets(self):
        # Name with numbers
        response = self.app.post('/api/book', json={'name': 'Alex123', 'department': 'ITSM'})
        self.assertEqual(response.status_code, 400)
        self.assertIn("only contain alphabets", json.loads(response.data)['error'])

    def test_name_validation_length(self):
        # Name too long
        response = self.app.post('/api/book', json={'name': 'A' * 16, 'department': 'ITSM'})
        self.assertEqual(response.status_code, 400)
        self.assertIn("maximum 15 characters", json.loads(response.data)['error'])

    @patch('app.datetime')
    def test_time_restriction(self, mock_datetime):
        # 5 AM on a Monday
        mock_datetime.now.return_value = datetime(2023, 10, 23, 5, 0)
        mock_datetime.strftime = datetime.strftime

        response = self.app.post('/api/book', json={'name': 'EarlyBird', 'department': 'ITSM'})
        self.assertEqual(response.status_code, 400)
        self.assertIn("6 AM to 5 PM", json.loads(response.data)['error'])

if __name__ == '__main__':
    unittest.main()
