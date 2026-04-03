from flask import Flask, render_template, jsonify, request, Response, send_from_directory
import serial
import threading
import sqlite3
import datetime
import os
import time
import csv
import io
import io
import pandas as pd
from fpdf import FPDF
from datetime import datetime as dt, timedelta
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from flask import session
import jwt
import uuid
from werkzeug.utils import secure_filename
import hashlib
import re

def hash_uid(uid):
    """Hash RFID UID with a generic salt for storage security."""
    if not uid: return None
    # Use a fixed salt to ensure consistency when scanning
    salt = "aura_rfid_secure_salt_2026"
    return hashlib.sha256((uid + salt).encode()).hexdigest()

def sanitize_input(text):
    """Generic sanitizer for all text inputs to prevent XSS and command injection."""
    if not text: return ""
    if not isinstance(text, str): return text
    # Remove potentially dangerous characters
    cleaned = re.sub(r'[<>\"\'%;()&]', '', text)
    return cleaned.strip()

try:
    import mysql.connector
    from db_config import DB_CONFIG, USE_SQLITE
except ImportError:
    USE_SQLITE = True

app = Flask(__name__)
app.secret_key = 'supersectionskey_aura_rfid_change_this_in_prod'
app.config['JWT_SECRET_KEY'] = 'jwt_secret_key_aura_rfid_change_this_in_prod'
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = datetime.timedelta(hours=24)

def get_scoped_subject():
    """Returns the subject name if the user is a teacher, else None."""
    auth_header = request.headers.get('Authorization')
    if not auth_header: return None
    
    try:
        token = auth_header.split(" ")[1]
        user_data = decode_jwt_token(token)
        if user_data and user_data.get('role') == 'Teacher':
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT assigned_subject FROM users WHERE id = ?" if USE_SQLITE else "SELECT assigned_subject FROM users WHERE id = %s", (user_data['user_id'],))
            row = cursor.fetchone()
            conn.close()
            if row and row[0] != 'All':
                return row[0]
    except:
        pass
    return None

# --- Configuration ---
SERIAL_PORT = 'COM3'
BAUD_RATE = 9600
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_NAME = os.path.join(os.path.dirname(BASE_DIR), 'attendance.db')

app.config['UPLOAD_FOLDER'] = os.path.join(BASE_DIR, 'static', 'uploads')
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# Ensure upload directory exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

SMTP_SERVER = "smtp.gmail.com"  # Placeholder
SMTP_PORT = 587
SMTP_USER = os.environ.get("SMTP_USER", "")
SMTP_PASS = os.environ.get("SMTP_PASS", "")

class EmailManager:
    @staticmethod
    def send_email(to_email, subject, body):
        if not SMTP_USER or not SMTP_PASS:
            print(f"SMTP NOT CONFIGURED: Email to {to_email} skipped. Body: {body[:30]}...")
            return False
            
        try:
            msg = MIMEMultipart()
            msg['From'] = SMTP_USER
            msg['To'] = to_email
            msg['Subject'] = subject
            msg.attach(MIMEText(body, 'html'))
            
            server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
            server.starttls()
            server.login(SMTP_USER, SMTP_PASS)
            server.send_message(msg)
            server.quit()
            return True
        except Exception as e:
            print(f"Email failed: {e}")
            return False

def log_notification(n_type, student_id, title, message):
    conn = get_db_connection()
    cursor = conn.cursor()
    placeholder = '?' if USE_SQLITE else '%s'
    query = f"INSERT INTO notifications (type, student_id, title, message) VALUES ({placeholder}, {placeholder}, {placeholder}, {placeholder})"
    cursor.execute(query, (n_type, student_id, title, message))
    conn.commit()
    conn.close()

# JWT Configuration
def generate_jwt_token(user_id, username, role):
    payload = {
        'user_id': user_id,
        'username': username,
        'role': role,
        'exp': datetime.datetime.utcnow() + datetime.timedelta(hours=24),
        'iat': datetime.datetime.utcnow()
    }
    return jwt.encode(payload, app.config['JWT_SECRET_KEY'], algorithm='HS256')

def decode_jwt_token(token):
    try:
        payload = jwt.decode(token, app.config['JWT_SECRET_KEY'], algorithms=['HS256'])
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None

# --- Database Setup ---
def get_db_connection():
    if USE_SQLITE:
        conn = sqlite3.connect(DB_NAME)
        conn.execute("PRAGMA foreign_keys = ON")
        conn.row_factory = sqlite3.Row
        return conn
    else:
        return mysql.connector.connect(**DB_CONFIG)

def init_db():
    if USE_SQLITE:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                roll_number TEXT UNIQUE,
                rfid_uid TEXT UNIQUE NOT NULL,
                department TEXT DEFAULT 'ENTC',
                year TEXT,
                email TEXT,
                phone TEXT,
                photo_url TEXT,
                status TEXT DEFAULT 'Active',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS attendance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER,
                subject TEXT DEFAULT 'General',
                scan_date DATE DEFAULT (DATE('now')),
                scan_time TIME DEFAULT (TIME('now')),
                scan_time_out TIME DEFAULT NULL,
                scan_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                status TEXT DEFAULT 'Present',
                FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                type TEXT NOT NULL,
                student_id INTEGER,
                title TEXT,
                message TEXT,
                status TEXT DEFAULT 'Unread',
                sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (student_id) REFERENCES students (id)
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS subjects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                code TEXT UNIQUE,
                department_id INTEGER,
                FOREIGN KEY (department_id) REFERENCES departments(id) ON DELETE SET NULL
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS departments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                code TEXT UNIQUE
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject_id INTEGER,
                subject_name TEXT, -- Fallback
                start_time TIME NOT NULL,
                end_time TIME NOT NULL,
                day_of_week INTEGER, -- 0=Monday, 6=Sunday
                FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS config (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        ''')
        
        # Add default departments if empty
        cursor.execute("SELECT COUNT(*) FROM departments")
        if cursor.fetchone()[0] == 0:
            cursor.executemany("INSERT INTO departments (name, code) VALUES (?, ?)", [
                ('Electronics & Telecommunication', 'ENTC'),
                ('Computer Science', 'CS'),
                ('Information Technology', 'IT'),
                ('Mechanical', 'MECH')
            ])
            
        # Add default subjects if empty
        cursor.execute("SELECT COUNT(*) FROM subjects")
        if cursor.fetchone()[0] == 0:
            cursor.executemany("INSERT INTO subjects (name, code, department_id) VALUES (?, ?, ?)", [
                ('Mathematics', 'M3', 1),
                ('Electronics Circuits', 'EC', 1),
                ('Data Structures', 'DSA', 2),
                ('Operating Systems', 'OS', 2)
            ])

        # Add default config if empty
        cursor.execute("SELECT COUNT(*) FROM config")
        if cursor.fetchone()[0] == 0:
            cursor.executemany("INSERT INTO config (key, value) VALUES (?, ?)", [
                ('min_attendance_percentage', '75'),
                ('session_timeout_minutes', '60'),
                ('allow_late_entry', 'true')
            ])

        # Add default sessions if empty
        cursor.execute("SELECT COUNT(*) FROM sessions")
        if cursor.fetchone()[0] == 0:
            default_sessions = [
                (1, 'Mathematics', '09:00:00', '10:30:00', None),
                (2, 'Electronics Circuits', '10:45:00', '12:15:00', None),
                (3, 'Data Structures', '13:30:00', '15:00:00', None),
                (4, 'Operating Systems', '15:15:00', '16:45:00', None)
            ]
            cursor.executemany("INSERT INTO sessions (subject_id, subject_name, start_time, end_time, day_of_week) VALUES (?, ?, ?, ?, ?)", default_sessions)
        try:
            cursor.execute("ALTER TABLE attendance ADD COLUMN scan_time_out TIME DEFAULT NULL")
        except sqlite3.OperationalError:
            pass
        
        cursor.execute("SELECT COUNT(*) FROM students")
        if cursor.fetchone()[0] == 0:
            default_students = [
                ('Adwaith Gopinath', 'ENTC25001', hash_uid('A3B2C1D0E5F6'), 'ENTC', 'SE', 'adwaith@example.com', '1234567890', 'https://picsum.photos/seed/student1/200/200.jpg'),
                ('Diksha Srivastava', 'ENTC24002', hash_uid('B4C3D2E1F6A5'), 'ENTC', 'TE', 'diksha@example.com', '0987654321', 'https://picsum.photos/seed/student2/200/200.jpg'),
                ('Rahul Kumar', 'CS25003', hash_uid('C5D4E3F2A6B7'), 'CS', 'SE', 'rahul@example.com', '9876543210', 'https://picsum.photos/seed/student3/200/200.jpg'),
                ('Priya Sharma', 'IT24004', hash_uid('D6E5F4C3B7A8'), 'IT', 'TE', 'priya@example.com', '8765432109', 'https://picsum.photos/seed/student4/200/200.jpg'),
                ('Amit Patel', 'MECH23005', hash_uid('E7F6D5C4A8B9'), 'MECH', 'BE', 'amit@example.com', '7654321098', 'https://picsum.photos/seed/student5/200/200.jpg'),
                ('Neha Singh', 'CIVIL22006', hash_uid('F8A7E6D5C9B0'), 'CIVIL', 'BE', 'neha@example.com', '6543210987', 'https://picsum.photos/seed/student6/200/200.jpg'),
                ('Vikram Reddy', 'ENTC25007', hash_uid('A1B2C3D4E5F6'), 'ENTC', 'SE', 'vikram@example.com', '5432109876', 'https://picsum.photos/seed/student7/200/200.jpg'),
                ('Anjali Nair', 'CS24008', hash_uid('B2C3D4E5F6A7'), 'CS', 'TE', 'anjali@example.com', '4321098765', 'https://picsum.photos/seed/student8/200/200.jpg')
            ]
            cursor.executemany('''INSERT INTO students (name, roll_number, rfid_uid, department, year, email, phone, photo_url) 
                                VALUES (?, ?, ?, ?, ?, ?, ?, ?)''', default_students)
        
        # Add sample attendance data
        cursor.execute("SELECT COUNT(*) FROM attendance")
        if cursor.fetchone()[0] == 0:
            # Get student IDs for attendance records
            cursor.execute("SELECT id FROM students")
            student_ids = [row[0] for row in cursor.fetchall()]
            
            sample_attendance = []
            import datetime
            import random
            
            for i, student_id in enumerate(student_ids[:5]):  # Add attendance for first 5 students
                # Add attendance for today
                today = datetime.date.today()
                scan_time = datetime.time(9 + i, 15 + i, 0)  # Different times
                sample_attendance.append((student_id, 'General', today, scan_time, None, 'Present'))
                
                # Add attendance for yesterday
                yesterday = today - datetime.timedelta(days=1)
                scan_time_yesterday = datetime.time(8 + i, 45 + i, 0)
                sample_attendance.append((student_id, 'General', yesterday, scan_time_yesterday, datetime.time(17, 30, 0), 'Present'))
            
            cursor.executemany('''INSERT INTO attendance (student_id, subject, scan_date, scan_time, scan_time_out, status) 
                                VALUES (?, ?, ?, ?, ?, ?)''', sample_attendance)
        
        # Create Users Table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                email TEXT UNIQUE,
                role TEXT DEFAULT 'Admin',
                assigned_subject TEXT DEFAULT 'All',
                first_name TEXT,
                last_name TEXT,
                phone TEXT,
                profile_photo TEXT,
                rfid_uid TEXT UNIQUE,
                status TEXT DEFAULT 'Active',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_login TIMESTAMP,
                FOREIGN KEY (rfid_uid) REFERENCES students(rfid_uid) ON DELETE SET NULL
            )
        ''')
        
        cursor.execute("SELECT COUNT(*) FROM users")
        if cursor.fetchone()[0] == 0:
            # Create default admin user
            admin_pw_hash = generate_password_hash('admin123')
            cursor.execute("""INSERT INTO users (username, password, email, role, first_name, last_name) 
                             VALUES (?, ?, ?, ?, ?, ?)""", 
                             ('admin', admin_pw_hash, 'admin@aura.com', 'Admin', 'System', 'Administrator'))
            
            # Create default teacher user
            teacher_pw_hash = generate_password_hash('teacher123')
            cursor.execute("""INSERT INTO users (username, password, email, role, first_name, last_name, assigned_subject) 
                             VALUES (?, ?, ?, ?, ?, ?, ?)""", 
                             ('teacher', teacher_pw_hash, 'teacher@aura.com', 'Teacher', 'John', 'Doe', 'Mathematics'))

        conn.commit()
        conn.close()
    else:
        # MySQL Initialization
        conn = mysql.connector.connect(
            host=DB_CONFIG['host'],
            user=DB_CONFIG['user'],
            password=DB_CONFIG['password']
        )
        cursor = conn.cursor()
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS {DB_CONFIG['database']}")
        cursor.execute(f"USE {DB_CONFIG['database']}")
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS students (
                id INT AUTO_INCREMENT PRIMARY KEY,
                name VARCHAR(255) NOT NULL,
                roll_number VARCHAR(50) UNIQUE,
                rfid_uid VARCHAR(100) UNIQUE NOT NULL,
                department VARCHAR(100) DEFAULT 'ENTC',
                year VARCHAR(20),
                email VARCHAR(255),
                phone VARCHAR(20),
                photo_url TEXT,
                status VARCHAR(20) DEFAULT 'Active',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INT AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(100) UNIQUE NOT NULL,
                password VARCHAR(255) NOT NULL,
                email VARCHAR(255) UNIQUE,
                role VARCHAR(50) DEFAULT 'Admin',
                assigned_subject VARCHAR(100) DEFAULT 'All',
                first_name VARCHAR(100),
                last_name VARCHAR(100),
                phone VARCHAR(20),
                profile_photo TEXT,
                rfid_uid VARCHAR(100) UNIQUE,
                status VARCHAR(20) DEFAULT 'Active',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_login TIMESTAMP NULL,
                FOREIGN KEY (rfid_uid) REFERENCES students(rfid_uid) ON DELETE SET NULL
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS attendance (
                id INT AUTO_INCREMENT PRIMARY KEY,
                student_id INT,
                subject VARCHAR(100) DEFAULT 'General',
                scan_date DATE NOT NULL,
                scan_time TIME NOT NULL,
                scan_time_out TIME DEFAULT NULL,
                scan_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                status VARCHAR(50) DEFAULT 'Present',
                FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
            )
        ''')
        
        cursor.execute("SELECT COUNT(*) FROM students")
        if cursor.fetchone()[0] == 0:
            default_students = [
                ('Adwaith Gopinath', 'ENTC-001', hash_uid('A3B2C1D0'), 'ENTC', 'SE', 'adwaith@example.com', '1234567890'),
                ('Diksha Srivastava', 'ENTC-002', hash_uid('12345678'), 'ENTC', 'SE', 'diksha@example.com', '0987654321')
            ]
            cursor.executemany('''INSERT INTO students (name, roll_number, rfid_uid, department, year, email, phone) 
                                VALUES (%s, %s, %s, %s, %s, %s, %s)''', default_students)
        
        try:
            cursor.execute("ALTER TABLE attendance ADD COLUMN scan_time_out TIME DEFAULT NULL")
        except mysql.connector.Error:
            pass
        
        cursor.execute("SELECT COUNT(*) FROM users")
        if cursor.fetchone()[0] == 0:
            # Create default admin user
            admin_pw_hash = generate_password_hash('admin123')
            cursor.execute("""INSERT INTO users (username, password, email, role, first_name, last_name) 
                             VALUES (%s, %s, %s, %s, %s, %s)""", 
                             ('admin', admin_pw_hash, 'admin@aura.com', 'Admin', 'System', 'Administrator'))
            
            # Create default teacher user
            teacher_pw_hash = generate_password_hash('teacher123')
            cursor.execute("""INSERT INTO users (username, password, email, role, first_name, last_name, assigned_subject) 
                             VALUES (%s, %s, %s, %s, %s, %s, %s)""", 
                             ('teacher', teacher_pw_hash, 'teacher@aura.com', 'Teacher', 'John', 'Doe', 'Mathematics'))
        conn.commit()
        conn.close()


# --- Memory Cache for Scan Optimization ---
last_scans = {} # {uid: timestamp}
SCAN_TIMEOUT = 10 
CURRENT_SUBJECT = "General"
LAST_SCANNED_CARD = {"uid": None, "timestamp": 0}

def get_active_session():
    now_time = datetime.datetime.now().strftime("%H:%M:%S")
    conn = get_db_connection()
    cursor = conn.cursor()
    placeholder = '?' if USE_SQLITE else '%s'
    
    query = f"SELECT subject FROM sessions WHERE start_time <= {placeholder} AND end_time >= {placeholder}"
    cursor.execute(query, (now_time, now_time))
    row = cursor.fetchone()
    conn.close()
    
    if row:
        return row[0]
    return "General"

# --- Helpers ---
def record_attendance(uid, subject=None):
    sub = subject or get_active_session()
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Check if student is active and exists
    placeholder = '?' if USE_SQLITE else '%s'
    
    hashed_uid = hash_uid(uid)
    cursor.execute(f"SELECT id, name, roll_number FROM students WHERE rfid_uid = {placeholder} AND status = 'Active'", (hashed_uid,))
    student_row = cursor.fetchone()
    
    if student_row:
        student_id = student_row[0]
        student_name = student_row[1]
        roll_number = student_row[2]
        
        # Prevent Rapid Duplicate Scans (Hardware Level)
        now = time.time()
        if uid in last_scans and (now - last_scans[uid]) < SCAN_TIMEOUT:
            conn.close()
            return {"status": "ignored", "message": "Scan ignored (too soon)"}
        
        last_scans[uid] = now
        
        # Prevent Duplicate Entry (Same student, same day, same subject)
        today = datetime.date.today().isoformat()
        curr_time = datetime.datetime.now().strftime("%H:%M:%S")
        
        cursor.execute(f"SELECT id, scan_time_out FROM attendance WHERE student_id = {placeholder} AND scan_date = {placeholder} AND subject = {placeholder}", 
                       (student_id, today, sub))
        existing_record = cursor.fetchone()
        
        if existing_record:
            # If already has time_out, it's a full duplicate
            if existing_record[1]: 
                conn.close()
                return {
                    "status": "duplicate", 
                    "message": "Attendance already recorded for this session.", 
                    "name": student_name,
                    "roll": roll_number
                }
            else:
                # Mark Time-out
                cursor.execute(f"UPDATE attendance SET scan_time_out = {placeholder} WHERE id = {placeholder}", (curr_time, existing_record[0]))
                conn.commit()
                conn.close()
                return {
                    "status": "success", 
                    "message": f"Time-out recorded for {student_name}", 
                    "name": student_name,
                    "roll": roll_number,
                    "type": "out"
                }
        
        # Success - Record Time-in
        cursor.execute(f"INSERT INTO attendance (student_id, subject, scan_date, scan_time, status) VALUES ({placeholder}, {placeholder}, {placeholder}, {placeholder}, 'Present')", 
                       (student_id, sub, today, curr_time))
        conn.commit()
        
        # Update Last Scanned Card globally
        LAST_SCANNED_CARD["uid"] = uid
        LAST_SCANNED_CARD["name"] = student_name
        LAST_SCANNED_CARD["timestamp"] = time.time()
        
        conn.close()
        return {"status": "success", "message": f"Welcome, {student_name}!", "name": student_name}
    
    conn.close()
    return {"status": "error", "message": "Unknown or Inactive Tag!"}

@app.route('/api/rfid/last-scanned')
def get_last_scanned():
    return jsonify(LAST_SCANNED_CARD)

# --- Serial Background Worker ---
def serial_worker():
    import serial.tools.list_ports
    
    # Check if COM3 is available
    ports = serial.tools.list_ports.comports()
    com3_available = any(port.device == SERIAL_PORT for port in ports)
    
    if not com3_available:
        print(f"RFID Scanner on {SERIAL_PORT} not found. Running in simulation mode.")
        print("Connect an Arduino/RFID scanner to enable real-time scanning.")
        print("Use the web interface simulation buttons for testing.")
        
        # Sleep indefinitely or until the application is restarted
        while True:
            time.sleep(60)  # Sleep for 1 minute, then check again
            # Re-check ports periodically
            ports = serial.tools.list_ports.comports()
            if any(port.device == SERIAL_PORT for port in ports):
                print(f"RFID Scanner detected on {SERIAL_PORT}! Reconnecting...")
                break
    
    while True:
        try:
            print(f"Attempting to connect to RFID Scanner on {SERIAL_PORT}...")
            ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=0.1)
            print(f"Successfully connected on {SERIAL_PORT}")
            
            while True:
                if ser.in_waiting > 0:
                    line = ser.readline().decode('utf-8', errors='ignore').strip()
                    if line.startswith("UID:"):
                        uid = line.split(":")[1]
                        
                        # Update global last scanned (for registration)
                        global LAST_SCANNED_CARD
                        LAST_SCANNED_CARD = {"uid": uid, "timestamp": time.time()}
                        
                        result = record_attendance(uid)
                        
                        # Feedback to Hardware (Buzzer/LED/LCD)
                        if result['status'] == 'success':
                            # Send Name to LCD and Trigger Success Buzzer
                            ser.write(f"OK:{result['name']}\n".encode())
                        elif result['status'] == 'duplicate':
                            # Already marked
                            ser.write(f"DUP:{result['name']}\n".encode())
                        else:
                            # Unknown/Error
                            ser.write(f"ERR:Access Denied\n".encode())
                            
                time.sleep(0.1)
        except Exception as e:
            print(f"Serial Error: {e}. Retrying in 30 seconds...")
            time.sleep(30)  # Increased retry time to reduce spam

# --- Routes ---
@app.route('/')
def index(): return render_template('index.html')

# --- Auth Middleware ---
def jwt_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        token = request.headers.get('Authorization')
        if not token:
            return jsonify({"status": "error", "message": "Token is missing"}), 401
        
        try:
            # Remove 'Bearer ' prefix if present
            if token.startswith('Bearer '):
                token = token[7:]
            
            payload = decode_jwt_token(token)
            if not payload:
                return jsonify({"status": "error", "message": "Invalid or expired token"}), 401
            
            # Add user info to request context
            request.current_user = payload
            return f(*args, **kwargs)
        except Exception as e:
            return jsonify({"status": "error", "message": "Token validation failed"}), 401
    return decorated_function

def role_required(*allowed_roles):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not hasattr(request, 'current_user'):
                return jsonify({"status": "error", "message": "Authentication required"}), 401
            
            user_role = request.current_user.get('role')
            if user_role not in allowed_roles:
                return jsonify({"status": "error", "message": "Insufficient permissions"}), 403
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator

# Legacy session-based auth for backward compatibility
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({"status": "error", "message": "Unauthorized"}), 401
        return f(*args, **kwargs)
    return decorated_function

@app.route('/api/login', methods=['POST'])
def login():
    data = request.json
    username = data.get('username')
    password = data.get('password')
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    user = None
    if USE_SQLITE:
        cursor.execute("SELECT * FROM users WHERE LOWER(username) = LOWER(?) AND status = 'Active'", (username,))
        row = cursor.fetchone()
        if row: user = dict(row)
    else:
        cursor.execute("SELECT * FROM users WHERE LOWER(username) = LOWER(%s) AND status = 'Active'", (username,))
        row = cursor.fetchone()
        if row:
            columns = [col[0] for col in cursor.description]
            user = dict(zip(columns, row))
    
    print(f"LOGIN ATTEMPT - Username: '{username}', Password length: {len(password) if password else 0}")
    if user:
        print(f"USER FOUND - DB Hash: {user['password'][:20]}...")
        # Securely verify password using Werkzeug's native check
        if check_password_hash(user['password'], password):
            print("PASSWORD VERIFIED")
            # Update last login
            cursor.execute("UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE id = ?" if USE_SQLITE else "UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE id = %s", (user['id'],))
            conn.commit()
            
            # Generate JWT token
            token = generate_jwt_token(user['id'], user['username'], user['role'])
            
            # Set session for backward compatibility
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = user['role']
            
            user_info = {
                "id": user['id'],
                "username": user['username'],
                "email": user.get('email'),
                "role": user['role'],
                "first_name": user.get('first_name'),
                "last_name": user.get('last_name'),
                "profile_photo": user.get('profile_photo')
            }
            
            return jsonify({
                "status": "success", 
                "token": token,
                "user": user_info
            })
    
    conn.close()
    return jsonify({"status": "error", "message": "Invalid credentials"}), 401

@app.route('/api/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({"status": "success"})

@app.route('/api/check-auth')
def check_auth():
    # Check JWT token first
    token = request.headers.get('Authorization')
    if token and token.startswith('Bearer '):
        token = token[7:]
        payload = decode_jwt_token(token)
        if payload:
            return jsonify({
                "authenticated": True, 
                "user": {
                    "id": payload.get('user_id'),
                    "username": payload.get('username'), 
                    "role": payload.get('role')
                }
            })
    
    # Fallback to session check
    if 'user_id' in session:
        return jsonify({
            "authenticated": True, 
            "user": {
                "username": session['username'], 
                "role": session['role']
            }
        })
    return jsonify({"authenticated": False})


# User Registration and Management API
@app.route('/api/register', methods=['POST'])
@jwt_required
@role_required('Admin')
def register_user():
    data = request.json
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        placeholder = '?' if USE_SQLITE else '%s'
        
        # Check if username or email already exists
        cursor.execute(f"SELECT id FROM users WHERE username = {placeholder} OR email = {placeholder}", 
                      (data['username'], data.get('email')))
        if cursor.fetchone():
            return jsonify({"status": "error", "message": "Username or email already exists"}), 400
        
        # Hash password
        pw_hash = generate_password_hash(data['password'])
        
        # Insert new user
        cursor.execute(f'''
            INSERT INTO users (username, password, email, role, first_name, last_name, phone, rfid_uid, assigned_subject) 
            VALUES ({placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder})
        ''', (
            data['username'], pw_hash, data.get('email'), data.get('role', 'Student'),
            data.get('first_name'), data.get('last_name'), data.get('phone'), data.get('rfid_uid'),
            data.get('assigned_subject', 'All')
        ))
        
        conn.commit()
        return jsonify({"status": "success", "message": "User registered successfully"})
        
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 400
    finally:
        conn.close()

@app.route('/api/users', methods=['GET'])
@jwt_required
@role_required('Admin')
def get_users():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    role = request.args.get('role')
    status = request.args.get('status', 'Active')
    
    query = "SELECT id, username, email, role, first_name, last_name, phone, status, created_at, last_login FROM users WHERE 1=1"
    params = []
    
    placeholder = '?' if USE_SQLITE else '%s'
    if role:
        query += f" AND role = {placeholder}"
        params.append(role)
    if status:
        query += f" AND status = {placeholder}"
        params.append(status)
    
    query += " ORDER BY created_at DESC"
    cursor.execute(query, params)
    
    if USE_SQLITE:
        users = [dict(row) for row in cursor.fetchall()]
    else:
        columns = [col[0] for col in cursor.description]
        users = [dict(zip(columns, row)) for row in cursor.fetchall()]
        
    conn.close()
    return jsonify(users)

@app.route('/api/users/<int:user_id>', methods=['PUT', 'DELETE'])
@jwt_required
@role_required('Admin')
def manage_user(user_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    placeholder = '?' if USE_SQLITE else '%s'
    
    if request.method == 'DELETE':
        cursor.execute(f"UPDATE users SET status = 'Inactive' WHERE id = {placeholder}", (user_id,))
    else:
        data = request.json
        update_fields = []
        params = []
        
        for field in ['username', 'email', 'role', 'first_name', 'last_name', 'phone', 'status']:
            if field in data:
                update_fields.append(f"{field} = {placeholder}")
                params.append(data[field])
        
        if 'password' in data and data['password']:
            update_fields.append(f"password = {placeholder}")
            params.append(generate_password_hash(data['password']))
        
        params.append(user_id)
        cursor.execute(f"UPDATE users SET {', '.join(update_fields)} WHERE id = {placeholder}", params)
    
    conn.commit()
    conn.close()
    return jsonify({"status": "success"})
# Profile Management API
@app.route('/api/profile', methods=['GET', 'PUT'])
@jwt_required
def manage_profile():
    user_id = request.current_user.get('user_id')
    conn = get_db_connection()
    cursor = conn.cursor()
    placeholder = '?' if USE_SQLITE else '%s'
    
    if request.method == 'GET':
        cursor.execute(f"""
            SELECT id, username, email, role, first_name, last_name, phone, profile_photo, rfid_uid, created_at, last_login 
            FROM users WHERE id = {placeholder}
        """, (user_id,))
        
        if USE_SQLITE:
            user = dict(cursor.fetchone())
        else:
            row = cursor.fetchone()
            columns = [col[0] for col in cursor.description]
            user = dict(zip(columns, row))
        
        # Get attendance percentage if user is a student
        if user['role'] == 'Student' and user['rfid_uid']:
            cursor.execute(f"""
                SELECT COUNT(*) as total_days, 
                       SUM(CASE WHEN status = 'Present' THEN 1 ELSE 0 END) as present_days
                FROM attendance a
                JOIN students s ON a.student_id = s.id
                WHERE s.rfid_uid = {placeholder}
            """, (user['rfid_uid'],))
            
            if USE_SQLITE:
                attendance_data = dict(cursor.fetchone())
            else:
                row = cursor.fetchone()
                columns = [col[0] for col in cursor.description]
                attendance_data = dict(zip(columns, row))
            
            if attendance_data['total_days'] > 0:
                user['attendance_percentage'] = round((attendance_data['present_days'] / attendance_data['total_days']) * 100, 2)
            else:
                user['attendance_percentage'] = 0
        
        conn.close()
        return jsonify(user)
    
    else:  # PUT
        data = request.json
        update_fields = []
        params = []
        
        for field in ['first_name', 'last_name', 'phone', 'email']:
            if field in data:
                update_fields.append(f"{field} = {placeholder}")
                params.append(data[field])
        
        if 'password' in data and data['password']:
            update_fields.append(f"password = {placeholder}")
            params.append(generate_password_hash(data['password']))
        
        params.append(user_id)
        cursor.execute(f"UPDATE users SET {', '.join(update_fields)} WHERE id = {placeholder}", params)
        
        conn.commit()
        conn.close()
        return jsonify({"status": "success", "message": "Profile updated successfully"})

@app.route('/api/profile/upload-photo', methods=['POST'])
@jwt_required
def upload_profile_photo():
    if 'photo' not in request.files:
        return jsonify({"status": "error", "message": "No photo file provided"}), 400
    
    file = request.files['photo']
    if file.filename == '':
        return jsonify({"status": "error", "message": "No file selected"}), 400
    
    user_id = request.current_user.get('user_id')
    
    # Generate unique filename
    filename = secure_filename(file.filename)
    file_extension = filename.rsplit('.', 1)[1].lower() if '.' in filename else ''
    
    if file_extension not in ['jpg', 'jpeg', 'png', 'gif']:
        return jsonify({"status": "error", "message": "Invalid file type"}), 400
    
    unique_filename = f"user_{user_id}_{int(time.time())}.{file_extension}"
    file_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
    
    file.save(file_path)
    
    # Update user profile photo in database
    conn = get_db_connection()
    cursor = conn.cursor()
    placeholder = '?' if USE_SQLITE else '%s'
    
    cursor.execute(f"UPDATE users SET profile_photo = {placeholder} WHERE id = {placeholder}", 
                  (unique_filename, user_id))
    conn.commit()
    conn.close()
    
    return jsonify({
        "status": "success", 
        "message": "Photo uploaded successfully",
        "photo_url": f"/api/uploads/{unique_filename}"
    })

@app.route('/api/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

# Bulk CSV Upload API
@app.route('/api/students/bulk-upload', methods=['POST'])
@jwt_required
@role_required('Admin')
def bulk_upload_students():
    if 'csv_file' not in request.files:
        return jsonify({"status": "error", "message": "No CSV file provided"}), 400
    
    file = request.files['csv_file']
    if file.filename == '':
        return jsonify({"status": "error", "message": "No file selected"}), 400
    
    if not file.filename.endswith('.csv'):
        return jsonify({"status": "error", "message": "Invalid file type. Please upload a CSV file"}), 400
    
    try:
        # Read CSV file
        stream = io.StringIO(file.stream.read().decode("UTF8"), newline=None)
        csv_reader = csv.DictReader(stream)
        
        conn = get_db_connection()
        cursor = conn.cursor()
        placeholder = '?' if USE_SQLITE else '%s'
        
        success_count = 0
        error_count = 0
        errors = []
        
        for row_num, row in enumerate(csv_reader, start=2):  # Start from 2 to account for header
            try:
                # Validate required fields
                if not row.get('name') or not row.get('rfid_uid'):
                    errors.append(f"Row {row_num}: Missing required fields (name, rfid_uid)")
                    error_count += 1
                    continue
                
                # Check if RFID UID already exists (hashed check)
                hashed_rid = hash_uid(row['rfid_uid'])
                cursor.execute(f"SELECT id FROM students WHERE rfid_uid = {placeholder}", (hashed_rid,))
                if cursor.fetchone():
                    errors.append(f"Row {row_num}: RFID UID already registered")
                    error_count += 1
                    continue
                
                # Insert student (hashed and sanitized)
                cursor.execute(f'''
                    INSERT INTO students (name, roll_number, rfid_uid, department, year, email, phone, status) 
                    VALUES ({placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder})
                ''', (
                    sanitize_name(row['name']),
                    row.get('roll_number', ''),
                    hash_uid(row['rfid_uid']),
                    row.get('department', 'ENTC'),
                    row.get('year', ''),
                    row.get('email', ''),
                    row.get('phone', ''),
                    row.get('status', 'Active')
                ))
                
                success_count += 1
                
            except Exception as e:
                errors.append(f"Row {row_num}: {str(e)}")
                error_count += 1
        
        conn.commit()
        conn.close()
        
        return jsonify({
            "status": "success",
            "message": f"Upload completed. {success_count} students added, {error_count} errors.",
            "success_count": success_count,
            "error_count": error_count,
            "errors": errors[:10]  # Return first 10 errors to avoid response size issues
        })
        
    except Exception as e:
        return jsonify({"status": "error", "message": f"Failed to process CSV: {str(e)}"}), 400
@app.route('/api/test/students')
def test_students():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM students")
        count = cursor.fetchone()[0]
        
        cursor.execute("SELECT name, roll_number FROM students LIMIT 3")
        sample = cursor.fetchall()
        
        conn.close()
        return jsonify({
            "status": "success",
            "total_students": count,
            "sample_students": sample
        })
    except Exception as e:
        return jsonify({
            "status": "error", 
            "message": str(e)
        })

@app.route('/api/students', methods=['GET', 'POST'])
# @jwt_required
# @role_required('Admin', 'Teacher')
def manage_students():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    if request.method == 'POST':
        data = request.json
        print("Received data:", data)  # Debug logging
        try:
            placeholder = '?' if USE_SQLITE else '%s'
            ins_query = f'''INSERT INTO students (name, roll_number, rfid_uid, department, year, email, phone, photo_url, status) 
                            VALUES ({placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder})'''
            cursor.execute(ins_query, 
                            (sanitize_name(data['name']), data['roll_number'], hash_uid(data['rfid_uid']), data['department'], data['year'], 
                             data.get('email'), data.get('phone'), data.get('photo_url'), data.get('status', 'Active')))
            conn.commit()
            print("Student saved successfully")  # Debug logging
            return jsonify({"status": "success"})
        except Exception as e:
            print("Error saving student:", str(e))  # Debug logging
            return jsonify({"status": "error", "message": str(e)}), 400
    
    dept = request.args.get('dept')
    year = request.args.get('year')
    status = request.args.get('status')
    
    query = "SELECT id, name, roll_number, rfid_uid, department, year, email, phone, photo_url, status FROM students WHERE 1=1"
    params = []
    
    placeholder = '?' if USE_SQLITE else '%s'
    if dept:
        query += f" AND department = {placeholder}"
        params.append(dept)
    if year:
        query += f" AND year = {placeholder}"
        params.append(year)
    if status:
        query += f" AND status = {placeholder}"
        params.append(status)
    
    query += " ORDER BY name ASC"
    cursor.execute(query, params)
    
    if USE_SQLITE:
        students = [dict(row) for row in cursor.fetchall()]
    else:
        # MySQL row processing
        columns = [col[0] for col in cursor.description]
        students = [dict(zip(columns, row)) for row in cursor.fetchall()]
        
    conn.close()
    return jsonify(students)

@app.route('/api/students/<int:id>', methods=['DELETE', 'PUT'])
# @jwt_required
# @role_required('Admin', 'Teacher')
def manage_student_by_id(id):
    conn = get_db_connection()
    cursor = conn.cursor()
    placeholder = '?' if USE_SQLITE else '%s'
    
    if request.method == 'DELETE':
        cursor.execute(f"DELETE FROM students WHERE id = {placeholder}", (id,))
        conn.commit()
        conn.close()
        return jsonify({"status": "success"})
    
    elif request.method == 'PUT':
        data = request.json
        fields = []
        values = []
        
        allowed_fields = ['name', 'roll_number', 'rfid_uid', 'department', 'year', 'email', 'phone', 'photo_url', 'status']
        for field in allowed_fields:
            if field in data:
                fields.append(f"{field} = {placeholder}")
                val = data[field]
                if field == 'name': val = sanitize_name(val)
                if field == 'rfid_uid': val = hash_uid(val)
                values.append(val)
        
        if not fields:
            conn.close()
            return jsonify({"status": "error", "message": "No fields to update"}), 400
            
        values.append(id)
        query = f"UPDATE students SET {', '.join(fields)} WHERE id = {placeholder}"
        cursor.execute(query, values)
        conn.commit()
        conn.close()
        return jsonify({"status": "success", "message": "Student updated successfully"})

@app.route('/api/students/next-roll')
def get_next_roll():
    dept = request.args.get('dept', 'ENTC')
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Try to find the last roll number for this department
    if USE_SQLITE:
        cursor.execute("SELECT roll_number FROM students WHERE roll_number LIKE ? ORDER BY id DESC LIMIT 1", (f'{dept}%',))
    else:
        cursor.execute("SELECT roll_number FROM students WHERE roll_number LIKE %s ORDER BY id DESC LIMIT 1", (f'{dept}%',))
        
    last = cursor.fetchone()
    conn.close()
    
    if last:
        last_roll = last[0] # e.g., ENTC-005
        import re
        match = re.search(r'(\d+)$', last_roll)
        if match:
            num = int(match.group(1)) + 1
            # Preserve prefix and padding
            prefix = last_roll[:match.start()]
            padding = len(match.group(1))
            return jsonify({"next_roll": f"{prefix}{str(num).zfill(padding)}"})
            
    # Default fallback
    return jsonify({"next_roll": f"{dept}-001"})

@app.route('/api/students/check-rfid/<uid>')
def check_student_rfid(uid):
    conn = get_db_connection()
    cursor = conn.cursor()
    placeholder = '?' if USE_SQLITE else '%s'
    hashed_uid = hash_uid(uid)
    cursor.execute(f"SELECT id, name FROM students WHERE rfid_uid = {placeholder}", (hashed_uid,))
    
    student = None
    row = cursor.fetchone()
    if row:
        if USE_SQLITE:
            student = dict(row)
        else:
            columns = [col[0] for col in cursor.description]
            student = dict(zip(columns, row))
            
    conn.close()
    return jsonify({"exists": bool(student), "student": student})

# Attendance & Stats API
@app.route('/api/attendance')
def get_attendance():
    subject = request.args.get('subject')
    conn = get_db_connection()
    cursor = conn.cursor()
    
    query = '''SELECT a.id, s.name, s.roll_number, s.department, s.year, s.rfid_uid, a.subject, a.scan_date, a.scan_time, a.scan_time_out, a.status 
                FROM attendance a 
                JOIN students s ON a.student_id = s.id '''
    params = []
    scoped = get_scoped_subject()
    
    where_clauses = []
    if subject and subject != 'All':
        where_clauses.append(f"a.subject = {placeholder}")
        params.append(subject)
    if scoped:
        where_clauses.append(f"a.subject = {placeholder}")
        params.append(scoped)
        
    if where_clauses:
        query += " WHERE " + " AND ".join(where_clauses)
        
    query += " ORDER BY a.scan_timestamp DESC LIMIT 1000"
    cursor.execute(query, params)
    
    if USE_SQLITE:
        data = [dict(row) for row in cursor.fetchall()]
    else:
        columns = [col[0] for col in cursor.description]
        data = []
        for row in cursor.fetchall():
            res = dict(zip(columns, row))
            if res.get('scan_date'): res['scan_date'] = str(res['scan_date'])
            if res.get('scan_time'): res['scan_time'] = str(res['scan_time'])
            if res.get('scan_time_out'): res['scan_time_out'] = str(res['scan_time_out'])
            data.append(res)
            
    conn.close()
    return jsonify(data)

@app.route('/api/student/dashboard')
@jwt_required
@role_required('Student')
def get_student_dashboard():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Get student's RFID/ID based on user login
    user_rfid = getattr(request.current_user, 'rfid_uid', None)
    if not user_rfid:
        # Fallback to fetching it from DB if not in token
        cursor.execute("SELECT rfid_uid FROM users WHERE id = ?", (request.current_user['user_id'],))
        row = cursor.fetchone()
        if row:
            user_rfid = row[0]
            
    if not user_rfid:
        conn.close()
        return jsonify({"status": "error", "message": "No RFID linked to this student account"}), 400
        
    cursor.execute("SELECT id, name, roll_number, department, year FROM students WHERE rfid_uid = ?", (user_rfid,))
    student = cursor.fetchone()
    
    if not student:
        conn.close()
        return jsonify({"status": "error", "message": "Student record not found"}), 404
        
    student_id = student[0]
    
    # Get stats
    cursor.execute("SELECT COUNT(*) FROM attendance WHERE student_id = ?", (student_id,))
    total_present = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM attendance WHERE student_id = ? AND scan_date = DATE('now')", (student_id,))
    present_today = cursor.fetchone()[0] > 0
    
    # Get total working days (distinct scan dates in attendance table for this student's department/generally)
    cursor.execute("SELECT COUNT(DISTINCT scan_date) FROM attendance")
    total_working_days = cursor.fetchone()[0] or 1
    
    overall_percentage = min(100, round((total_present / total_working_days) * 100))
    
    # Last 5 scans
    cursor.execute('''
        SELECT subject, scan_date, scan_time, status 
        FROM attendance 
        WHERE student_id = ? 
        ORDER BY scan_date DESC, scan_time DESC LIMIT 5
    ''', (student_id,))
    
    recent_scans = [dict(row) for row in cursor.fetchall()]

    conn.close()
    
    return jsonify({
        "status": "success",
        "student": dict(student),
        "stats": {
            "total_present": total_present,
            "present_today": present_today,
            "overall_percentage": overall_percentage,
            "total_working_days": total_working_days
        },
        "recent_scans": recent_scans
    })

@app.route('/api/stats')
def get_stats():
    subject = request.args.get('subject', 'General')
    conn = get_db_connection()
    cursor = conn.cursor()
    
    if USE_SQLITE:
        cursor.execute("SELECT COUNT(*) FROM students WHERE status='Active'")
        total = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM attendance WHERE scan_date = DATE('now') AND subject = ?", (subject,))
        today = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM attendance WHERE scan_date = DATE('now') AND scan_time > '09:00:00' AND subject = ?", (subject,))
        late = cursor.fetchone()[0]
        
        # Trend data (last 7 days)
        cursor.execute('''
            SELECT scan_date, COUNT(*) as count 
            FROM attendance 
            WHERE scan_date >= DATE('now', '-7 days')
            GROUP BY scan_date ORDER BY scan_date ASC
        ''')
        trend = [dict(row) for row in cursor.fetchall()]
    else:
        cursor.execute("SELECT COUNT(*) FROM students WHERE status='Active'")
        total = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM attendance WHERE scan_date = CURDATE() AND subject = %s", (subject,))
        today = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM attendance WHERE scan_date = CURDATE() AND scan_time > '09:00:00' AND subject = %s", (subject,))
        late = cursor.fetchone()[0]
        
        # Trend data (last 7 days)
        cursor.execute('''
            SELECT scan_date, COUNT(*) as count 
            FROM attendance 
            WHERE scan_date >= DATE_SUB(CURDATE(), INTERVAL 7 DAY)
            GROUP BY scan_date ORDER BY scan_date ASC
        ''')
        columns = [col[0] for col in cursor.description]
        trend = [dict(zip(columns, row)) for row in cursor.fetchall()]
        for t in trend: t['scan_date'] = str(t['scan_date'])
        
    conn.close()
    
    active_session = get_active_session()
    
    return jsonify({
        "total_students": total, 
        "present_today": today, 
        "late_arrivals": late,
        "active_session": active_session,
        "attendance_trend": trend
    })

@app.route('/api/attendance/clear', methods=['POST'])
@jwt_required
@role_required('Admin')
def clear_attendance():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM attendance")
    conn.commit()
    conn.close()
    return jsonify({"status": "success"})

@app.route('/api/attendance/daily-sheet')
def daily_sheet():
    subject = request.args.get('subject', 'General')
    conn = get_db_connection()
    cursor = conn.cursor()
    
    if USE_SQLITE:
        query = '''
            SELECT s.id, s.name, s.roll_number, s.year, s.department,
                   (SELECT COUNT(*) FROM attendance a WHERE a.student_id = s.id AND a.scan_date = DATE('now') AND a.subject = ?) as is_present
            FROM students s 
            WHERE s.status = 'Active' 
            ORDER BY s.roll_number ASC
        '''
        cursor.execute(query, (subject,))
        data = [dict(row) for row in cursor.fetchall()]
    else:
        query = '''
            SELECT s.id, s.name, s.roll_number, s.year, s.department,
                   (SELECT COUNT(*) FROM attendance a WHERE a.student_id = s.id AND a.scan_date = CURDATE() AND a.subject = %s) as is_present
            FROM students s 
            WHERE s.status = 'Active' 
            ORDER BY s.roll_number ASC
        '''
        cursor.execute(query, (subject,))
        columns = [col[0] for col in cursor.description]
        data = [dict(zip(columns, row)) for row in cursor.fetchall()]
        
    conn.close()
    return jsonify(data)

@app.route('/api/attendance/toggle', methods=['POST'])
# @jwt_required
# @role_required('Admin', 'Teacher')
def toggle_attendance():
    data = request.json
    student_id = data.get('student_id')
    mark_present = data.get('present') 
    subject = data.get('subject', 'General')
    
    conn = get_db_connection()
    cursor = conn.cursor()
    placeholder = '?' if USE_SQLITE else '%s'
    today = datetime.date.today().isoformat()
    curr_time = datetime.datetime.now().strftime("%H:%M:%S")
    
    if mark_present:
        query = f"SELECT id FROM attendance WHERE student_id = {placeholder} AND scan_date = {placeholder} AND subject = {placeholder}"
        cursor.execute(query, (student_id, today, subject))
        if not cursor.fetchone():
            ins_query = f"INSERT INTO attendance (student_id, subject, scan_date, scan_time, status) VALUES ({placeholder}, {placeholder}, {placeholder}, {placeholder}, 'Manual')"
            cursor.execute(ins_query, (student_id, subject, today, curr_time))
    else:
        del_query = f"DELETE FROM attendance WHERE student_id = {placeholder} AND scan_date = {placeholder} AND subject = {placeholder}"
        cursor.execute(del_query, (student_id, today, subject))
    
    conn.commit()
    conn.close()
    return jsonify({"status": "success"})


@app.route('/api/reports/analytics')
def get_reports_analytics():
    subject = request.args.get('subject')
    conn = get_db_connection()
    cursor = conn.cursor()
    placeholder = '?' if USE_SQLITE else '%s'
    
    scoped = get_scoped_subject()
    sub_filter = ""
    params = []
    
    active_subj = scoped or (subject if subject != 'All' else None)
    if active_subj:
        sub_filter = f" WHERE subject = {placeholder}"
        params.append(active_subj)
        
    cursor.execute(f"SELECT COUNT(DISTINCT scan_date) FROM attendance{sub_filter}", params)
    working_days = cursor.fetchone()[0] or 1
    
    query = f'''
        SELECT s.name, s.roll_number, s.department, s.year,
               COUNT(a.id) as days_present,
               (COUNT(a.id) * 100.0 / {working_days}) as percentage
        FROM students s
        LEFT JOIN attendance a ON s.id = a.student_id {" AND a.subject = " + placeholder if active_subj else ""}
        WHERE s.status = 'Active'
        GROUP BY s.id
        ORDER BY percentage DESC
    '''
    cursor.execute(query, params)
    
    if USE_SQLITE:
        data = [dict(row) for row in cursor.fetchall()]
    else:
        columns = [col[0] for col in cursor.description]
        data = [dict(zip(columns, row)) for row in cursor.fetchall()]

    conn.close()
    return jsonify({
        "overall_stats": data,
        "total_working_days": working_days
    })

@app.route('/api/reports/export/<format>')
def export_advanced(format):
    subject = request.args.get('subject')
    date = request.args.get('date')
    conn = get_db_connection()
    placeholder = '?' if USE_SQLITE else '%s'
    
    query = '''SELECT s.name, s.roll_number, s.department, s.year, a.subject, a.scan_date, a.scan_time, a.scan_time_out, a.status 
               FROM attendance a JOIN students s ON a.student_id = s.id '''
    params = []
    
    where_clauses = []
    scoped = get_scoped_subject()
    if scoped:
        where_clauses.append(f"a.subject = {placeholder}")
        params.append(scoped)
    elif subject and subject != 'All':
        where_clauses.append(f"a.subject = {placeholder}")
        params.append(subject)
    
    if date:
        where_clauses.append(f"a.scan_date = {placeholder}")
        params.append(date)
        
    if where_clauses:
        query += " WHERE " + " AND ".join(where_clauses)
        
    query += " ORDER BY a.scan_date DESC, a.scan_time DESC"
    
    df = pd.read_sql(query, conn, params=params)
    conn.close()
    
    if format == 'xlsx':
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            df.to_excel(writer, index=False, sheet_name='Attendance')
        output.seek(0)
        return Response(output.read(), mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        headers={"Content-disposition": "attachment; filename=attendance_report.xlsx"})
    
    elif format == 'pdf':
        from fpdf import FPDF
        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Arial", 'B', 16)
        pdf.cell(0, 10, "AURA Attendance Report", ln=True, align='C')
        pdf.set_font("Arial", size=10)
        pdf.cell(0, 10, f"Generated on: {dt.now().strftime('%Y-%m-%d %H:%M:%S')}", ln=True, align='C')
        pdf.ln(10)
        
        pdf.set_font("Arial", 'B', 10)
        cols = ['Name', 'Roll No', 'Dept', 'Date', 'Time']
        widths = [50, 40, 30, 30, 30]
        for i in range(len(cols)): pdf.cell(widths[i], 10, cols[i], border=1)
        pdf.ln()
        
        pdf.set_font("Arial", size=9)
        for _, row in df.iterrows():
            pdf.cell(widths[0], 10, str(row['name'])[:20], border=1)
            pdf.cell(widths[1], 10, str(row['roll_number']), border=1)
            pdf.cell(widths[2], 10, str(row['department']), border=1)
            pdf.cell(widths[3], 10, str(row['scan_date']), border=1)
            pdf.cell(widths[4], 10, str(row['scan_time']), border=1)
            pdf.ln()
            
        return Response(bytes(pdf.output()), mimetype="application/pdf",
                        headers={"Content-disposition": "attachment; filename=attendance_report.pdf"})
    
    elif format == 'csv':
        si = io.StringIO()
        df.to_csv(si, index=False)
        return Response(si.getvalue(), mimetype="text/csv", 
                        headers={"Content-disposition": "attachment; filename=attendance_report.csv"})

    return jsonify({"error": "Invalid format"}), 400

@app.route('/api/simulate/<uid>')
def simulate_scan(uid):
    subject = request.args.get('subject')
    return jsonify(record_attendance(uid, subject))

@app.route('/api/settings/subject', methods=['POST'])
@jwt_required
@role_required('Admin', 'Teacher')
def set_subject():
    global CURRENT_SUBJECT
    CURRENT_SUBJECT = request.json.get('subject', 'General')
    return jsonify({"status": "success", "current_subject": CURRENT_SUBJECT})

# Additional API endpoints for sidebar features
# Removed duplicate /api/attendance route

@app.route('/api/attendance/recent')
# @jwt_required
def get_recent_attendance():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Scoping for Access Control
    auth_header = request.headers.get('Authorization')
    scoped_subject = None
    if auth_header:
        token = auth_header.split(" ")[1]
        user_data = decode_jwt_token(token)
        if user_data and user_data.get('role') == 'Teacher':
            # Get teacher's assigned subject
            conn_u = get_db_connection()
            u_cursor = conn_u.cursor()
            u_cursor.execute("SELECT assigned_subject FROM users WHERE id = ?", (user_data['user_id'],))
            urow = u_cursor.fetchone()
            if urow and urow[0] != 'All':
                scoped_subject = urow[0]
            conn_u.close()

    conn = get_db_connection()
    cursor = conn.cursor()
    
    where_clause = "WHERE a.scan_date = DATE('now')" if USE_SQLITE else "WHERE a.scan_date = CURDATE()"
    params = []
    if scoped_subject:
        where_clause += " AND a.subject = ?" if USE_SQLITE else " AND a.subject = %s"
        params.append(scoped_subject)

    cursor.execute(f'''
        SELECT s.name, s.roll_number, s.department, s.year, s.rfid_uid as uid, a.subject, a.scan_time as time_in, a.scan_time_out as time_out, a.status
        FROM attendance a 
        JOIN students s ON a.student_id = s.id 
        {where_clause}
        ORDER BY a.scan_timestamp DESC 
        LIMIT 50
    ''', params)
    
    if USE_SQLITE:
        records = [dict(row) for row in cursor.fetchall()]
    else:
        columns = [col[0] for col in cursor.description]
        records = [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    conn.close()
    return jsonify(records)

@app.route('/api/reports')
# @jwt_required
def get_reports():
    reports = [
        {
            "id": "daily_report",
            "type": "daily",
            "title": "Daily Attendance Report",
            "description": "Attendance records for the current day",
            "icon": "fas fa-calendar-day",
            "color": "blue"
        },
        {
            "id": "weekly_report",
            "type": "weekly",
            "title": "Weekly Attendance Report", 
            "description": "Attendance summary for the current week",
            "icon": "fas fa-calendar-week",
            "color": "green"
        },
        {
            "id": "monthly_report",
            "type": "monthly",
            "title": "Monthly Attendance Report",
            "description": "Comprehensive monthly attendance analysis",
            "icon": "fas fa-calendar-alt",
            "color": "purple"
        },
        {
            "id": "analytics_report",
            "type": "analytics",
            "title": "Performance Analysis",
            "description": "Individual attendance ranking and risk student analysis",
            "icon": "fas fa-chart-line",
            "color": "orange"
        }
    ]
    return jsonify(reports)

@app.route('/api/reports/weekly')
def weekly_report():
    subject = request.args.get('subject')
    conn = get_db_connection()
    cursor = conn.cursor()
    placeholder = '?' if USE_SQLITE else '%s'
    
    # Calculate start and end of week
    today = datetime.date.today()
    start_of_week = today - timedelta(days=today.weekday())
    
    query = f'''SELECT s.name, s.roll_number, s.department, a.scan_date, a.scan_time, a.subject, a.status 
                FROM attendance a JOIN students s ON a.student_id = s.id 
                WHERE a.scan_date >= {placeholder}'''
    params = [start_of_week.isoformat()]
    
    scoped = get_scoped_subject()
    if scoped:
        query += f" AND a.subject = {placeholder}"
        params.append(scoped)
    elif subject and subject != 'All':
        query += f" AND a.subject = {placeholder}"
        params.append(subject)
        
    query += " ORDER BY a.scan_date DESC, a.scan_time DESC"
    cursor.execute(query, params)
    
    if USE_SQLITE:
        data = [dict(row) for row in cursor.fetchall()]
    else:
        columns = [col[0] for col in cursor.description]
        data = [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    conn.close()
    return jsonify(data)

@app.route('/api/reports/daily')
def daily_report_api():
    date = request.args.get('date') or dt.now().strftime('%Y-%m-%d')
    subject = request.args.get('subject')
    conn = get_db_connection()
    cursor = conn.cursor()
    placeholder = '?' if USE_SQLITE else '%s'
    
    query = f'''SELECT s.name, s.roll_number, s.department, a.scan_date, a.scan_time, a.subject, a.status 
                FROM attendance a JOIN students s ON a.student_id = s.id 
                WHERE a.scan_date = {placeholder}'''
    params = [date]
    scoped = get_scoped_subject()
    if scoped:
        query += f" AND a.subject = {placeholder}"
        params.append(scoped)
    elif subject and subject != 'All':
        query += f" AND a.subject = {placeholder}"
        params.append(subject)
        
    query += " ORDER BY a.scan_time DESC"
    cursor.execute(query, params)
    
    if USE_SQLITE:
        data = [dict(row) for row in cursor.fetchall()]
    else:
        columns = [col[0] for col in cursor.description]
        data = [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    conn.close()
    return jsonify(data)

@app.route('/api/reports/monthly')
def monthly_report_api():
    month = request.args.get('month') # expected YYYY-MM
    subject = request.args.get('subject')
    conn = get_db_connection()
    cursor = conn.cursor()
    placeholder = '?' if USE_SQLITE else '%s'
    
    if USE_SQLITE:
        m_filter = "strftime('%Y-%m', scan_date) = ?"
    else:
        m_filter = "DATE_FORMAT(scan_date, '%Y-%m') = %s"
        
    query = f'''SELECT s.name, s.roll_number, s.department, a.scan_date, a.scan_time, a.subject, a.status 
                FROM attendance a JOIN students s ON a.student_id = s.id 
                WHERE {m_filter}'''
    params = [month]
    scoped = get_scoped_subject()
    if scoped:
        query += f" AND a.subject = {placeholder}"
        params.append(scoped)
    elif subject and subject != 'All':
        query += f" AND a.subject = {placeholder}"
        params.append(subject)
        
    query += " ORDER BY a.scan_date DESC, a.scan_time DESC"
    cursor.execute(query, params)
    
    if USE_SQLITE:
        data = [dict(row) for row in cursor.fetchall()]
    else:
        columns = [col[0] for col in cursor.description]
        data = [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    conn.close()
    return jsonify(data)

@app.route('/reports/printable')
@jwt_required
def printable_report():
    report_type = request.args.get('type', 'daily')
    subject = request.args.get('subject', 'All')
    date = request.args.get('date', datetime.date.today().isoformat())
    
    # We can reuse the API logic or just render a template
    # For simplicity, returning a clean HTML here
    conn = get_db_connection()
    cursor = conn.cursor()
    placeholder = '?' if USE_SQLITE else '%s'
    
    query = '''SELECT s.name, s.roll_number, s.department, a.scan_date, a.scan_time, a.scan_time_out, a.status, a.subject 
               FROM attendance a JOIN students s ON a.student_id = s.id '''
    params = []
    
    if report_type == 'daily':
        query += f" WHERE a.scan_date = {placeholder}"
        params.append(date)
    elif report_type == 'monthly':
        if USE_SQLITE:
            query += f" WHERE STRFTIME('%Y-%m', a.scan_date) = {placeholder}"
        else:
            query += f" WHERE DATE_FORMAT(a.scan_date, '%Y-%m') = {placeholder}"
        params.append(date[:7])
    
    scoped = get_scoped_subject()
    if scoped:
        query += f" AND a.subject = {placeholder}"
        params.append(scoped)
    elif subject != 'All':
        query += f" AND a.subject = {placeholder}"
        params.append(subject)
        
    cursor.execute(query, params)
    records = [dict(row) if USE_SQLITE else dict(zip([c[0] for c in cursor.description], row)) for row in cursor.fetchall()]
    conn.close()
    
    html = f"""
    <html>
    <head>
        <title>{report_type.capitalize()} Attendance Report - {date}</title>
        <style>
            body {{ font-family: 'Inter', sans-serif; padding: 20px; color: #333; }}
            .header {{ text-align: center; margin-bottom: 30px; border-bottom: 2px solid #333; padding-bottom: 10px; }}
            table {{ width: 100%; border-collapse: collapse; margin-top: 20px; }}
            th, td {{ border: 1px solid #ddd; padding: 12px; text-align: left; }}
            th {{ background-color: #f2f2f2; font-weight: bold; }}
            tr:nth-child(even) {{ background-color: #f9f9f9; }}
            .footer {{ margin-top: 40px; text-align: right; font-size: 0.8rem; }}
            @media print {{
                .no-print {{ display: none; }}
                body {{ padding: 0; }}
            }}
            .btn-print {{ 
                background: #00d2ff; color: white; border: none; padding: 10px 20px; 
                border-radius: 5px; cursor: pointer; float: right; margin-bottom: 20px;
            }}
        </style>
    </head>
    <body onload="window.print()">
        <div class="header">
            <h1>AURA Attendance Management System</h1>
            <h2>{report_type.capitalize()} Report: {subject}</h2>
            <p>Date: {date}</p>
        </div>
        
        <button class="btn-print no-print" onclick="window.print()">Print Report</button>
        
        <table>
            <thead>
                <tr>
                    <th>Student Name</th>
                    <th>Roll Number</th>
                    <th>Dept</th>
                    <th>Date</th>
                    <th>Time In</th>
                    <th>Time Out</th>
                    <th>Status</th>
                </tr>
            </thead>
            <tbody>
                {"".join([f"<tr><td>{r['name']}</td><td>{r['roll_number']}</td><td>{r['department']}</td><td>{r['scan_date']}</td><td>{r['scan_time']}</td><td>{r.get('scan_time_out') or '-'}</td><td>{r['status']}</td></tr>" for r in records])}
            </tbody>
        </table>
        
        <div class="footer">
            <p>Generated by AURA RFID Attendance System on {dt.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
        </div>
    </body>
    </html>
    """
    return html

@app.route('/api/analytics')
# @jwt_required
def get_analytics():
    conn = get_db_connection()
    cursor = conn.cursor()
    placeholder = '?' if USE_SQLITE else '%s'
    
    # 1. Weekly Trends (Last 7 Days)
    cursor.execute('''
        SELECT scan_date, COUNT(*) as count
        FROM attendance 
        WHERE scan_date >= DATE('now', '-7 days')
        GROUP BY scan_date ORDER BY scan_date
    ''' if USE_SQLITE else '''
        SELECT scan_date, COUNT(id) as count
        FROM attendance 
        WHERE scan_date >= DATE_SUB(CURDATE(), INTERVAL 7 DAY)
        GROUP BY scan_date ORDER BY scan_date
    ''')
    trend_rows = cursor.fetchall()
    weekly_labels = [str(r[0]) for r in trend_rows]
    weekly_values = [r[1] for r in trend_rows]

    # 2. Monthly Comparison (Last 6 Months)
    cursor.execute('''
        SELECT STRFTIME('%Y-%m', scan_date) as month, COUNT(*) as count
        FROM attendance 
        WHERE scan_date >= DATE('now', '-6 months')
        GROUP BY month ORDER BY month
    ''' if USE_SQLITE else '''
        SELECT DATE_FORMAT(scan_date, '%Y-%m') as month, COUNT(*) as count
        FROM attendance 
        WHERE scan_date >= DATE_SUB(CURDATE(), INTERVAL 6 MONTH)
        GROUP BY month ORDER BY month
    ''')
    monthly_rows = cursor.fetchall()
    monthly_labels = [r[0] for r in monthly_rows]
    monthly_values = [r[1] for r in monthly_rows]

    # 3. Individual Performance (Top 10 and Low Attendance)
    cursor.execute("SELECT COUNT(DISTINCT scan_date) FROM attendance")
    total_sessions_row = cursor.fetchone()
    total_sessions = total_sessions_row[0] if total_sessions_row else 1
    if total_sessions == 0: total_sessions = 1
    
    cursor.execute('''
        SELECT s.name, COUNT(a.id) as presence_count, s.roll_number, s.id
        FROM students s
        LEFT JOIN attendance a ON s.id = a.student_id
        WHERE s.status = 'Active'
        GROUP BY s.id
        ORDER BY presence_count DESC
    ''')
    all_perf = cursor.fetchall()
    
    performance = []
    at_risk = []
    for row in all_perf:
        name, count, roll, sid = row
        pct = round((count / total_sessions) * 100, 1)
        performance.append({"name": name, "percentage": pct})
        if pct < 75:
            at_risk.append({"name": name, "percentage": pct, "roll": roll})

    # 4. Department Distribution
    cursor.execute("SELECT department, COUNT(*) FROM students GROUP BY department")
    dept_rows = cursor.fetchall()
    dept_labels = [r[0] for r in dept_rows]
    dept_counts = [r[1] for r in dept_rows]

    conn.close()
    return jsonify({
        "status": "success",
        "weekly": {"labels": weekly_labels, "values": weekly_values},
        "monthly": {"labels": monthly_labels, "values": monthly_values},
        "performance": performance[:10], # Top 10 for graph
        "at_risk": at_risk, # All at risk students
        "departments": {"labels": dept_labels, "values": dept_counts}
    })

@app.route('/api/attendance/clear-logs', methods=['POST'])
@jwt_required
@role_required('Admin')
def clear_attendance_logs():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("DELETE FROM attendance WHERE scan_date < DATE('now')" if USE_SQLITE else "DELETE FROM attendance WHERE scan_date < CURDATE()")
    conn.commit()
    conn.close()
    
    return jsonify({"status": "success", "message": "Old attendance logs cleared"})

# Enhanced attendance sheet endpoints
@app.route('/api/attendance/<int:record_id>', methods=['PUT'])
@jwt_required
@role_required('Admin', 'Teacher')
def update_attendance_record(record_id):
    data = request.json
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Check if record exists
    cursor.execute("SELECT id FROM attendance WHERE id = ?", (record_id,))
    if not cursor.fetchone():
        conn.close()
        return jsonify({"status": "error", "message": "Record not found"}), 404
    
    # Update record
    update_fields = []
    update_values = []
    
    if 'status' in data:
        update_fields.append("status = ?")
        update_values.append(data['status'])
    
    if 'scan_time_out' in data:
        update_fields.append("scan_time_out = ?")
        update_values.append(data['scan_time_out'])
    
    if 'subject' in data:
        update_fields.append("subject = ?")
        update_values.append(data['subject'])
    
    if not update_fields:
        conn.close()
        return jsonify({"status": "error", "message": "No valid fields to update"}), 400
    
    update_values.append(record_id)
    cursor.execute(f"UPDATE attendance SET {', '.join(update_fields)} WHERE id = ?", update_values)
    conn.commit()
    conn.close()
    
    return jsonify({"status": "success", "message": "Record updated successfully"})

@app.route('/api/attendance/<int:record_id>', methods=['DELETE'])
@jwt_required
@role_required('Admin')
def delete_attendance_record(record_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Check if record exists
    cursor.execute("SELECT id FROM attendance WHERE id = ?", (record_id,))
    if not cursor.fetchone():
        conn.close()
        return jsonify({"status": "error", "message": "Record not found"}), 404
    
    # Delete record
    cursor.execute("DELETE FROM attendance WHERE id = ?", (record_id,))
    conn.commit()
    conn.close()
    
    return jsonify({"status": "success", "message": "Record deleted successfully"})

@app.route('/api/attendance/export')
@jwt_required
def export_attendance_sheet():
    format_type = request.args.get('format', 'csv')
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT s.name, s.roll_number, a.subject, a.scan_date, a.scan_time, a.scan_time_out, a.status
        FROM attendance a 
        JOIN students s ON a.student_id = s.id 
        ORDER BY a.scan_timestamp DESC
    ''')
    
    if USE_SQLITE:
        records = [dict(row) for row in cursor.fetchall()]
    else:
        columns = [col[0] for col in cursor.description]
        records = [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    conn.close()
    
    if format_type == 'csv':
        import csv
        import io
        
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write header
        writer.writerow(['Name', 'Roll Number', 'Subject', 'Date', 'Time In', 'Time Out', 'Status'])
        
        # Write data
        for record in records:
            writer.writerow([
                record['name'],
                record['roll_number'],
                record['subject'],
                record['scan_date'],
                record['scan_time'],
                record['scan_time_out'] or '',
                record['status']
            ])
        
        output.seek(0)
        return Response(output.getvalue(), mimetype="text/csv",
                        headers={"Content-disposition": f"attachment; filename=attendance_export_{dt.now().strftime('%Y%m%d')}.csv"})
    
    elif format_type == 'excel':
        df = pd.DataFrame(records)
        output = io.BytesIO()
        
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            df.to_excel(writer, index=False, sheet_name='Attendance')
        
        output.seek(0)
        return Response(output.read(), mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        headers={"Content-disposition": f"attachment; filename=attendance_export_{dt.now().strftime('%Y%m%d')}.xlsx"})
    
    else:
        return jsonify({"error": "Invalid format"}), 400

@app.route('/api/students/<int:student_id>', methods=['PUT'])
@jwt_required
@role_required('Admin', 'Teacher')
def update_student(student_id):
    data = request.json
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Check if student exists
    cursor.execute("SELECT id FROM students WHERE id = ?", (student_id,))
    if not cursor.fetchone():
        conn.close()
        return jsonify({"status": "error", "message": "Student not found"}), 404
    
    # Check for duplicate roll number (excluding current student)
    cursor.execute("SELECT id FROM students WHERE roll_number = ? AND id != ?", (data.get('roll_number'), student_id))
    if cursor.fetchone():
        conn.close()
        return jsonify({"status": "error", "message": "Roll number already exists"}), 400
    
    # Update student
    update_fields = []
    update_values = []
    
    if 'name' in data:
        update_fields.append("name = ?")
        update_values.append(data['name'])
    
    if 'roll_number' in data:
        update_fields.append("roll_number = ?")
        update_values.append(data['roll_number'])
    
    if 'rfid_uid' in data:
        update_fields.append("rfid_uid = ?")
        update_values.append(data['rfid_uid'])
    
    if 'department' in data:
        update_fields.append("department = ?")
        update_values.append(data['department'])
    
    if 'year' in data:
        update_fields.append("year = ?")
        update_values.append(data['year'])
    
    if 'email' in data:
        update_fields.append("email = ?")
        update_values.append(data['email'])
    
    if 'phone' in data:
        update_fields.append("phone = ?")
        update_values.append(data['phone'])
    
    if 'photo_url' in data:
        update_fields.append("photo_url = ?")
        update_values.append(data['photo_url'])
    
    if 'status' in data:
        update_fields.append("status = ?")
        update_values.append(data['status'])
    
    if not update_fields:
        conn.close()
        return jsonify({"status": "error", "message": "No valid fields to update"}), 400
    
    update_values.append(student_id)
    cursor.execute(f"UPDATE students SET {', '.join(update_fields)} WHERE id = ?", update_values)
    conn.commit()
    conn.close()
    
    return jsonify({"status": "success", "message": "Student updated successfully"})

@app.route('/api/students/<int:student_id>', methods=['DELETE'])
@jwt_required
@role_required('Admin')
def delete_student(student_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Check if student exists
    cursor.execute("SELECT id FROM students WHERE id = ?", (student_id,))
    if not cursor.fetchone():
        conn.close()
        return jsonify({"status": "error", "message": "Student not found"}), 404
    
    # Delete student (also delete related attendance records)
    cursor.execute("DELETE FROM attendance WHERE student_id = ?", (student_id,))
    cursor.execute("DELETE FROM students WHERE id = ?", (student_id,))
    conn.commit()
    conn.close()
    
    return jsonify({"status": "success", "message": "Student deleted successfully"})

@app.route('/api/rfid/last-scanned')
def get_last_scanned_rfid():
    global LAST_SCANNED_CARD
    if LAST_SCANNED_CARD and LAST_SCANNED_CARD.get('uid'):
        return jsonify({
            "uid": LAST_SCANNED_CARD['uid'],
            "timestamp": LAST_SCANNED_CARD['timestamp']
        })
    return jsonify({"uid": None, "timestamp": None})

@app.route('/api/students/export')
@jwt_required
def export_students():
    format_type = request.args.get('format', 'csv')
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT name, roll_number, rfid_uid, department, year, email, phone, status, created_at
        FROM students 
        ORDER BY name
    ''')
    
    if USE_SQLITE:
        students = [dict(row) for row in cursor.fetchall()]
    else:
        columns = [col[0] for col in cursor.description]
        students = [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    conn.close()
    
    if format_type == 'csv':
        import csv
        import io
        
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write header
        writer.writerow(['Name', 'Roll Number', 'RFID UID', 'Department', 'Year', 'Email', 'Phone', 'Status', 'Created At'])
        
        # Write data
        for student in students:
            writer.writerow([
                student['name'],
                student['roll_number'],
                student['rfid_uid'] or '',
                student['department'],
                student['year'],
                student['email'] or '',
                student['phone'] or '',
                student['status'],
                student['created_at']
            ])
        
        output.seek(0)
        return Response(output.getvalue(), mimetype="text/csv",
                        headers={"Content-disposition": f"attachment; filename=students_export_{dt.now().strftime('%Y%m%d')}.csv"})
    
    elif format_type == 'excel':
        df = pd.DataFrame(students)
        output = io.BytesIO()
        
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            df.to_excel(writer, index=False, sheet_name='Students')
        
        output.seek(0)
        return Response(output.read(), mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        headers={"Content-disposition": f"attachment; filename=students_export_{dt.now().strftime('%Y%m%d')}.xlsx"})
    
    else:
        return jsonify({"error": "Invalid format"}), 400

@app.route('/api/notifications')
def get_recent_notifications():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    query = '''
        SELECT n.*, s.name as student_name 
        FROM notifications n 
        LEFT JOIN students s ON n.student_id = s.id 
        ORDER BY n.sent_at DESC 
        LIMIT 20
    '''
    cursor.execute(query)
    
    if USE_SQLITE:
        data = [dict(row) for row in cursor.fetchall()]
    else:
        columns = [col[0] for col in cursor.description]
        data = [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    conn.close()
    return jsonify(data)

@app.route('/api/notifications/trigger-test', methods=['POST'])
def trigger_test_notification():
    n_type = request.json.get('type', 'Absence')
    student_id = request.json.get('student_id', 1)
    
    # Get student info
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT name, email, roll_number FROM students WHERE id = ?", (student_id,))
    student = cursor.fetchone()
    conn.close()
    
    if not student:
        return jsonify({"status": "error", "message": "Student not found"}), 404
        
    title = f"{n_type} Alert: {student['name']}"
    message = f"Student {student['name']} (Roll: {student['roll_number']}) was marked as ABSENT today."
    
    if n_type == 'Low Attendance':
        message = f"Student {student['name']} attendance has dropped below 75%."
        
    log_notification(n_type, student_id, title, message)
    
    # Attempt real email if student has email
    if student['email']:
        EmailManager.send_email(
            student['email'], 
            f"AURA Alert: {n_type}", 
            f"<h3>Attendance Notification</h3><p>{message}</p>"
        )
        
    return jsonify({"status": "success", "message": f"{n_type} notification triggered successfully."})

# --- Admin Management Endpoints ---

@app.route('/api/admin/subjects', methods=['GET', 'POST'])
@jwt_required
@role_required('Admin')
def manage_subjects():
    conn = get_db_connection()
    cursor = conn.cursor()
    placeholder = '?' if USE_SQLITE else '%s'
    
    if request.method == 'POST':
        data = request.json
        try:
            cursor.execute(f"INSERT INTO subjects (name, code, department_id) VALUES ({placeholder}, {placeholder}, {placeholder})",
                           (data['name'], data.get('code'), data.get('department_id')))
            conn.commit()
            return jsonify({"status": "success"})
        except Exception as e:
            return jsonify({"status": "error", "message": str(e)}), 400
    
    cursor.execute("SELECT s.*, d.name as department_name FROM subjects s LEFT JOIN departments d ON s.department_id = d.id")
    subjects = [dict(row) if USE_SQLITE else dict(zip([c[0] for c in cursor.description], row)) for row in cursor.fetchall()]
    conn.close()
    return jsonify(subjects)

@app.route('/api/admin/subjects/<int:id>', methods=['DELETE', 'PUT'])
@jwt_required
@role_required('Admin')
def manage_subject_by_id(id):
    conn = get_db_connection()
    cursor = conn.cursor()
    placeholder = '?' if USE_SQLITE else '%s'
    
    if request.method == 'DELETE':
        cursor.execute(f"DELETE FROM subjects WHERE id = {placeholder}", (id,))
        conn.commit()
    elif request.method == 'PUT':
        data = request.json
        cursor.execute(f"UPDATE subjects SET name = {placeholder}, code = {placeholder}, department_id = {placeholder} WHERE id = {placeholder}",
                       (data['name'], data.get('code'), data.get('department_id'), id))
        conn.commit()
    
    conn.close()
    return jsonify({"status": "success"})

@app.route('/api/admin/departments', methods=['GET', 'POST'])
@jwt_required
@role_required('Admin')
def manage_departments():
    conn = get_db_connection()
    cursor = conn.cursor()
    placeholder = '?' if USE_SQLITE else '%s'
    
    if request.method == 'POST':
        data = request.json
        try:
            cursor.execute(f"INSERT INTO departments (name, code) VALUES ({placeholder}, {placeholder})",
                           (data['name'], data.get('code')))
            conn.commit()
            return jsonify({"status": "success"})
        except Exception as e:
            return jsonify({"status": "error", "message": str(e)}), 400
            
    cursor.execute("SELECT * FROM departments")
    depts = [dict(row) if USE_SQLITE else dict(zip([c[0] for c in cursor.description], row)) for row in cursor.fetchall()]
    conn.close()
    return jsonify(depts)

@app.route('/api/admin/departments/<int:id>', methods=['DELETE', 'PUT'])
@jwt_required
@role_required('Admin')
def manage_department_by_id(id):
    conn = get_db_connection()
    cursor = conn.cursor()
    placeholder = '?' if USE_SQLITE else '%s'
    
    if request.method == 'DELETE':
        cursor.execute(f"DELETE FROM departments WHERE id = {placeholder}", (id,))
        conn.commit()
    elif request.method == 'PUT':
        data = request.json
        cursor.execute(f"UPDATE departments SET name = {placeholder}, code = {placeholder} WHERE id = {placeholder}",
                       (data['name'], data.get('code'), id))
        conn.commit()
        
    conn.close()
    return jsonify({"status": "success"})

@app.route('/api/admin/config', methods=['GET', 'POST'])
@jwt_required
@role_required('Admin')
def manage_config():
    conn = get_db_connection()
    cursor = conn.cursor()
    placeholder = '?' if USE_SQLITE else '%s'
    
    if request.method == 'POST':
        data = request.json
        for key, value in data.items():
            if USE_SQLITE:
                cursor.execute("INSERT OR REPLACE INTO config (key, value) VALUES (?, ?)", (key, str(value)))
            else:
                cursor.execute("INSERT INTO config (key, value) VALUES (%s, %s) ON DUPLICATE KEY UPDATE value = %s", (key, str(value), str(value)))
        conn.commit()
        return jsonify({"status": "success"})
        
    cursor.execute("SELECT * FROM config")
    config = {row[0]: row[1] for row in cursor.fetchall()}
    conn.close()
    return jsonify(config)

@app.route('/api/admin/sessions', methods=['GET', 'POST'])
@jwt_required
@role_required('Admin')
def manage_sessions_admin():
    conn = get_db_connection()
    cursor = conn.cursor()
    placeholder = '?' if USE_SQLITE else '%s'
    
    if request.method == 'POST':
        data = request.json
        try:
            cursor.execute(f"INSERT INTO sessions (subject_id, subject_name, start_time, end_time, day_of_week) VALUES ({placeholder}, {placeholder}, {placeholder}, {placeholder}, {placeholder})",
                           (data.get('subject_id'), data.get('subject_name'), data['start_time'], data['end_time'], data.get('day_of_week')))
            conn.commit()
            return jsonify({"status": "success"})
        except Exception as e:
            return jsonify({"status": "error", "message": str(e)}), 400
            
    cursor.execute("SELECT s.*, sub.name as subject_real_name FROM sessions s LEFT JOIN subjects sub ON s.subject_id = sub.id")
    sessions = [dict(row) if USE_SQLITE else dict(zip([c[0] for c in cursor.description], row)) for row in cursor.fetchall()]
    conn.close()
    return jsonify(sessions)

@app.route('/api/admin/sessions/<int:id>', methods=['DELETE'])
@jwt_required
@role_required('Admin')
def delete_session_admin(id):
    conn = get_db_connection()
    cursor = conn.cursor()
    placeholder = '?' if USE_SQLITE else '%s'
    cursor.execute(f"DELETE FROM sessions WHERE id = {placeholder}", (id,))
    conn.commit()
    conn.close()
    return jsonify({"status": "success"})

@app.errorhandler(404)
def not_found_error(error):
    return jsonify({"status": "error", "message": "Resource not found", "error_code": 404}), 404

@app.errorhandler(500)
def internal_error(error):
    return jsonify({"status": "error", "message": "Internal server error occurred", "error_code": 500}), 500

if __name__ == '__main__':
    init_db()
    threading.Thread(target=serial_worker, daemon=True).start()
    app.run(debug=True, port=5000)
