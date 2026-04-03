import sqlite3
import os
from werkzeug.security import check_password_hash, generate_password_hash

# Connect to database
db_path = os.path.join(os.path.dirname(os.path.abspath('server')), 'attendance.db')
print(f"Database path: {db_path}")

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Check if users table exists
cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='users'")
table_exists = cursor.fetchone()
print(f"Users table exists: {table_exists is not None}")

if table_exists:
    # Get table structure
    cursor.execute("PRAGMA table_info(users)")
    columns = cursor.fetchall()
    print("\nUsers table structure:")
    for col in columns:
        print(f"  {col}")
    
    # Check users
    cursor.execute("SELECT * FROM users")
    users = cursor.fetchall()
    print(f"\nNumber of users: {len(users)}")
    
    for user in users:
        print(f"User: {user}")
        
    # Test admin login
    cursor.execute("SELECT password FROM users WHERE username = ?", ('admin',))
    result = cursor.fetchone()
    if result:
        stored_hash = result[0]
        print(f"\nStored hash for admin: {stored_hash}")
        test_result = check_password_hash('admin123', stored_hash)
        print(f"Password check result: {test_result}")
    else:
        print("\nNo admin user found!")
        
else:
    print("Users table does not exist. Creating it...")
    # Create users table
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
            last_login TIMESTAMP,
            FOREIGN KEY (rfid_uid) REFERENCES students(rfid_uid) ON DELETE SET NULL
        )
    ''')
    
    # Create default admin user
    admin_pw_hash = generate_password_hash('admin123')
    cursor.execute("INSERT INTO users (username, password, email, role, first_name, last_name) VALUES (?, ?, ?, ?, ?, ?)", 
                   ('admin', admin_pw_hash, 'admin@aura.com', 'Admin', 'System', 'Administrator'))
    
    # Create default teacher user
    teacher_pw_hash = generate_password_hash('teacher123')
    cursor.execute("INSERT INTO users (username, password, email, role, first_name, last_name) VALUES (?, ?, ?, ?, ?, ?)", 
                   ('teacher', teacher_pw_hash, 'teacher@aura.com', 'Teacher', 'John', 'Doe'))
    
    conn.commit()
    print("Users table created with default users.")

conn.close()
