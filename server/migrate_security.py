import sqlite3
import os
from werkzeug.security import generate_password_hash

# Define DB path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_NAME = os.path.join(os.path.dirname(BASE_DIR), 'attendance.db')

def migrate():
    print(f"Connecting to {DB_NAME}...")
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    # 1. Add assigned_subject column if missing
    cursor.execute("PRAGMA table_info(users)")
    columns = [row[1] for row in cursor.fetchall()]
    
    if 'assigned_subject' not in columns:
        print("Adding 'assigned_subject' column to 'users' table...")
        cursor.execute("ALTER TABLE users ADD COLUMN assigned_subject TEXT DEFAULT 'All'")
    
    # 2. Update passwords to Werkzeug format
    print("Updating user passwords to secure hashes...")
    admin_hash = generate_password_hash('admin123')
    teacher_hash = generate_password_hash('teacher123')
    
    cursor.execute("UPDATE users SET password = ? WHERE username = 'admin'", (admin_hash,))
    
    # Check if teacher exists
    cursor.execute("SELECT id FROM users WHERE username = 'teacher'")
    teacher = cursor.fetchone()
    if teacher:
        cursor.execute("UPDATE users SET password = ?, assigned_subject = 'Mathematics' WHERE username = 'teacher'", (teacher_hash,))
    else:
        print("Teacher user not found, inserting default...")
        cursor.execute("""INSERT INTO users (username, password, email, role, first_name, last_name, assigned_subject) 
                         VALUES (?, ?, ?, ?, ?, ?, ?)""", 
                         ('teacher', teacher_hash, 'teacher@aura.com', 'Teacher', 'John', 'Doe', 'Mathematics'))
                         
    conn.commit()
    conn.close()
    print("Migration completed successfully.")

if __name__ == "__main__":
    migrate()
