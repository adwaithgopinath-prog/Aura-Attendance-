import sqlite3
import os
import hashlib

# Connect to database
db_path = os.path.join(os.path.dirname(os.path.abspath('server')), 'attendance.db')
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Clear existing users
cursor.execute("DELETE FROM users")

# Simple MD5 hashing for testing (not for production!)
def simple_hash(password):
    return hashlib.sha256(password.encode()).hexdigest()

# Create users with simple hashes
admin_hash = simple_hash('admin123')
teacher_hash = simple_hash('teacher123')

cursor.execute("INSERT INTO users (username, password, email, role, first_name, last_name) VALUES (?, ?, ?, ?, ?, ?)", 
               ('admin', admin_hash, 'admin@aura.com', 'Admin', 'System', 'Administrator'))

cursor.execute("INSERT INTO users (username, password, email, role, first_name, last_name) VALUES (?, ?, ?, ?, ?, ?)", 
               ('teacher', teacher_hash, 'teacher@aura.com', 'Teacher', 'John', 'Doe'))

conn.commit()

# Verify
cursor.execute("SELECT username, password FROM users")
users = cursor.fetchall()

print("Created users with simple SHA256 hashes:")
for username, password_hash in users:
    test_password = 'admin123' if username == 'admin' else 'teacher123'
    test_hash = hashlib.sha256(test_password.encode()).hexdigest()
    is_valid = test_hash == password_hash
    print(f"{username}: {is_valid}")

conn.close()
print("\nDatabase updated with simple hashes!")
