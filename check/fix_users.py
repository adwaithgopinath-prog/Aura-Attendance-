import sqlite3
import os
from werkzeug.security import generate_password_hash

# Connect to database
db_path = os.path.join(os.path.dirname(os.path.abspath('server')), 'attendance.db')
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Clear existing users and create fresh ones
cursor.execute("DELETE FROM users")

# Create default admin user with fresh hash
admin_pw_hash = generate_password_hash('admin123', method='pbkdf2:sha256')
cursor.execute("INSERT INTO users (username, password, email, role, first_name, last_name) VALUES (?, ?, ?, ?, ?, ?)", 
               ('admin', admin_pw_hash, 'admin@aura.com', 'Admin', 'System', 'Administrator'))

# Create default teacher user with fresh hash
teacher_pw_hash = generate_password_hash('teacher123', method='pbkdf2:sha256')
cursor.execute("INSERT INTO users (username, password, email, role, first_name, last_name) VALUES (?, ?, ?, ?, ?, ?)", 
               ('teacher', teacher_pw_hash, 'teacher@aura.com', 'Teacher', 'John', 'Doe'))

conn.commit()

# Verify the users
cursor.execute("SELECT username, password, role FROM users")
users = cursor.fetchall()
print("Created users:")
for user in users:
    print(f"  Username: {user[0]}, Role: {user[2]}")

# Test the passwords
from werkzeug.security import check_password_hash
for user in users:
    username, password_hash, role = user
    test_password = 'admin123' if username == 'admin' else 'teacher123'
    is_valid = check_password_hash(test_password, password_hash)
    print(f"  {username} password check: {is_valid}")

conn.close()
print("\nDatabase updated successfully!")
