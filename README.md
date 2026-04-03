# RFID-Based Smart Attendance System

A professional IoT-based attendance tracking system for ENTC students and MBA aspirants. This project combines hardware (Arduino + RFID) with a modern software stack (Python/Flask + MySQL) to create a real-world business solution.

## 🚀 Features
- **Real-time RFID Scanning**: Instant detection and logging of student attendance.
- **Smart Backend**: Python-based server handling serial data and database interactions.
- **Modern Dashboard**: Premium UI for viewing and managing attendance logs.
- **Business Logic**: Prevents duplicate entries per day and generates analytics.
- **Exportable Reports**: Download attendance data in CSV format.

## 🛠️ Tech Stack
- **Hardware**: Arduino Uno, RC522 RFID Reader.
- **Embedded**: Arduino C/C++.
- **Backend**: Python, Flask, MySQL.
- **Frontend**: HTML5, CSS3 (Vanilla), JavaScript (ES6+).

## 📂 Project Structure
- `/arduino`: Firmware for the Arduino Uno and RC522 module.
- `/server`: Flask application, API endpoints, and database handlers.
- `/frontend`: Web dashboard files (HTML, CSS, JS).

## 📝 Setup Instructions
1. **Hardware**: Connect RC522 to Arduino Uno (refer to `/arduino` wiring comments).
2. **Database**: Import `schema.sql` into your MySQL server.
3. **Backend**: Install dependencies using `pip install -r requirements.txt`.
4. **Run**: Start the Flask server with `python app.py`.
