import sqlite3
import os
from werkzeug.security import generate_password_hash, check_password_hash

# Test password hashing
print("Testing password hashing:")

# Test different methods
methods = ['pbkdf2:sha256', 'pbkdf2:sha1', 'scrypt']
for method in methods:
    hash_val = generate_password_hash('admin123', method=method)
    check_val = check_password_hash(hash_val, 'admin123')
    print(f"Method {method}: {check_val}")

# Simple test
simple_hash = generate_password_hash('admin123')
simple_check = check_password_hash(simple_hash, 'admin123')
print(f"Default method: {simple_check}")
print(f"Hash: {simple_hash}")

# Now update database with working hash
db_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'attendance.db')
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Clear and recreate with working hash
cursor.execute("DELETE FROM users")

working_admin_hash = generate_password_hash('admin123')
working_teacher_hash = generate_password_hash('teacher123')

cursor.execute("INSERT INTO users (username, password, email, role, first_name, last_name) VALUES (?, ?, ?, ?, ?, ?)", 
               ('admin', working_admin_hash, 'admin@aura.com', 'Admin', 'System', 'Administrator'))

cursor.execute("INSERT INTO users (username, password, email, role, first_name, last_name) VALUES (?, ?, ?, ?, ?, ?)", 
               ('teacher', working_teacher_hash, 'teacher@aura.com', 'Teacher', 'John', 'Doe'))

conn.commit()

# Final verification
cursor.execute("SELECT username, password FROM users")
users = cursor.fetchall()

print("\nFinal verification:")
for username, password_hash in users:
    test_password = 'admin123' if username == 'admin' else 'teacher123'
    is_valid = check_password_hash(password_hash, test_password)
    print(f"{username}: {is_valid}")

conn.close()
