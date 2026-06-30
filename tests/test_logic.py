import unittest
import json
import os
from datetime import datetime
from app import app, DATA_FILE, save_data
from unittest.mock import patch

class ParkingTest(unittest.TestCase):
    def setUp(self):
        self.app = app.test_client()
        # Initial state
        self.initial_data = {
            "date": datetime.now().strftime('%Y-%m-%d'),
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
        save_data(self.initial_data)

    def test_priority_itsm(self):
        # ITSM should get 84, 85, 86, 17
        for i in range(4):
            response = self.app.post('/api/book',
                                     json={'name': f'ITSM_{i}', 'department': 'ITSM'})
            self.assertEqual(response.status_code, 200)
            data = json.loads(response.data)
            self.assertIn(data['slot'], ["84", "85", "86", "17"])

    def test_priority_qa(self):
        # QA should get 18, 19, 20
        for i in range(3):
            response = self.app.post('/api/book',
                                     json={'name': f'QA_{i}', 'department': 'QA'})
            self.assertEqual(response.status_code, 200)
            data = json.loads(response.data)
            self.assertIn(data['slot'], ["18", "19", "20"])

    def test_automatic_giveaway_to_qa(self):
        # Book all QA slots
        for i in range(3):
            self.app.post('/api/book', json={'name': f'QA_{i}', 'department': 'QA'})

        # Next QA booking should take an ITSM slot
        response = self.app.post('/api/book', json={'name': 'QA_Extra', 'department': 'QA'})
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertIn(data['slot'], ["84", "85", "86", "17"])

    def test_automatic_giveaway_to_itsm(self):
        # Book all ITSM slots
        for i in range(4):
            self.app.post('/api/book', json={'name': f'ITSM_{i}', 'department': 'ITSM'})

        # Next ITSM booking should take a QA slot
        response = self.app.post('/api/book', json={'name': 'ITSM_Extra', 'department': 'ITSM'})
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertIn(data['slot'], ["18", "19", "20"])

    @patch('app.datetime')
    def test_time_restriction_before(self, mock_datetime):
        # 5 AM on a Monday
        mock_datetime.now.return_value = datetime(2023, 10, 23, 5, 0)
        mock_datetime.strftime = datetime.strftime

        response = self.app.post('/api/book', json={'name': 'EarlyBird', 'department': 'ITSM'})
        self.assertEqual(response.status_code, 400)
        self.assertIn("6 AM to 5 PM", json.loads(response.data)['error'])

    @patch('app.datetime')
    def test_time_restriction_after(self, mock_datetime):
        # 6 PM on a Monday
        mock_datetime.now.return_value = datetime(2023, 10, 23, 18, 0)
        mock_datetime.strftime = datetime.strftime

        response = self.app.post('/api/book', json={'name': 'LateOwl', 'department': 'ITSM'})
        self.assertEqual(response.status_code, 400)
        self.assertIn("6 AM to 5 PM", json.loads(response.data)['error'])

    @patch('app.datetime')
    def test_weekend_restriction(self, mock_datetime):
        # Saturday
        mock_datetime.now.return_value = datetime(2023, 10, 21, 10, 0)
        mock_datetime.strftime = datetime.strftime

        response = self.app.post('/api/book', json={'name': 'WeekendUser', 'department': 'ITSM'})
        self.assertEqual(response.status_code, 400)
        self.assertIn("weekdays", json.loads(response.data)['error'].lower())

if __name__ == '__main__':
    unittest.main()
