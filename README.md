# SmartPark - Parking Booking PWA

A Progressive Web App for managing parking slot bookings for ITSM and QA departments.

## Features
- Real-time parking slot availability.
- Priority-based booking logic.
- PWA features: Installable, offline support (basic), responsive design.
- Restrictions: Booking open 6 AM - 5 PM on weekdays.

## Prerequisites
- Python 3.x
- pip

## Installation

1. Install the required dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Running the App

1. Start the Flask server:
   ```bash
   python app.py
   ```
2. Open your browser and navigate to `http://127.0.0.1:5000`.

## Testing

To run the backend logic tests:
```bash
PYTHONPATH=. python3 tests/test_logic.py
```

## Project Structure
- `app.py`: Flask backend with booking logic.
- `static/`: Frontend files (HTML, Manifest, Service Worker, Icons).
- `bookings.json`: Data storage file.
- `requirements.txt`: Python dependencies.
