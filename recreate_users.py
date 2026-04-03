import sqlite3
import os
from werkzeug.security import generate_password_hash

# Connect to database
db_path = os.path.join(os.path.dirname(os.path.abspath('server')), 'attendance.db')
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Drop and recreate users table with proper structure
cursor.execute("DROP TABLE IF EXISTS users")

cursor.execute('''
    CREATE TABLE users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        email TEXT UNIQUE,
        role TEXT DEFAULT 'Admin',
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

# Create default admin user
admin_pw_hash = generate_password_hash('admin123', method='pbkdf2:sha256')
cursor.execute("INSERT INTO users (username, password, email, role, first_name, last_name) VALUES (?, ?, ?, ?, ?, ?)", 
               ('admin', admin_pw_hash, 'admin@aura.com', 'Admin', 'System', 'Administrator'))

# Create default teacher user
teacher_pw_hash = generate_password_hash('teacher123', method='pbkdf2:sha256')
cursor.execute("INSERT INTO users (username, password, email, role, first_name, last_name) VALUES (?, ?, ?, ?, ?, ?)", 
               ('teacher', teacher_pw_hash, 'teacher@aura.com', 'Teacher', 'John', 'Doe'))

conn.commit()

# Verify users
cursor.execute("SELECT username, password, role FROM users")
users = cursor.fetchall()
print("Created users:")
for user in users:
    print(f"  Username: {user[0]}, Role: {user[2]}")

# Test passwords
from werkzeug.security import check_password_hash
for user in users:
    username, password_hash, role = user
    test_password = 'admin123' if username == 'admin' else 'teacher123'
    is_valid = check_password_hash(test_password, password_hash)
    print(f"  {username} password check: {is_valid}")

conn.close()
print("\nDatabase recreated successfully!")
