import sqlite3
import os
from werkzeug.security import generate_password_hash, check_password_hash
import time

def setup():
    print("Step 1: Connecting to database...")
    db_path = 'attendance.db'
    if os.path.exists(db_path):
        print(f"Database exists at {db_path}. Size: {os.path.getsize(db_path)} bytes.")
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    print("Step 2: Clearing users table...")
    try:
        cursor.execute("DELETE FROM users")
        print("Users table cleared.")
    except sqlite3.OperationalError as e:
        print(f"Error clearing users: {e}")
        if "no such table" in str(e).lower():
            print("Creating users table...")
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
                    last_login TIMESTAMP
                )
            ''')
            print("Users table created.")

    print("Step 3: Inserting default users...")
    admin_hash = generate_password_hash('admin123')
    teacher_hash = generate_password_hash('teacher123')
    
    cursor.execute("INSERT INTO users (username, password, email, role, first_name, last_name) VALUES (?, ?, ?, ?, ?, ?)", 
                   ('admin', admin_hash, 'admin@aura.com', 'Admin', 'System', 'Administrator'))
    cursor.execute("INSERT INTO users (username, password, email, role, first_name, last_name) VALUES (?, ?, ?, ?, ?, ?)", 
                   ('teacher', teacher_hash, 'teacher@aura.com', 'Teacher', 'John', 'Doe'))
    
    conn.commit()
    print("Database committed.")
    
    print("Step 4: Verifying users...")
    cursor.execute("SELECT username, password FROM users")
    rows = cursor.fetchall()
    for row in rows:
        uname, pw_hash = row
        test_pw = 'admin123' if uname == 'admin' else 'teacher123'
        match = check_password_hash(pw_hash, test_pw)
        print(f"User: {uname}, Password Match: {match}")
    
    conn.close()
    print("Connection closed.")

if __name__ == "__main__":
    setup()
