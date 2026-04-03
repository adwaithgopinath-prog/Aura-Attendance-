import sqlite3
import os
from werkzeug.security import generate_password_hash

base_dir = os.path.dirname(os.path.abspath(__file__))
db_path = os.path.join(os.path.dirname(base_dir), 'attendance.db')

def add_student_users():
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # Get all students
    cursor.execute("SELECT id, name, roll_number, rfid_uid, email, phone FROM students")
    students = cursor.fetchall()
    
    added_count = 0
    
    for student in students:
        # Create a username based on roll number, e.g., "student1", "student3"
        username = f"student{student['roll_number'].lower()}" if student['roll_number'] else f"student_{student['id']}"
        username = username.replace('-', '').replace(' ', '')
        
        # Check if user already exists
        cursor.execute("SELECT id FROM users WHERE username = ?", (username,))
        if cursor.fetchone():
            print(f"User {username} already exists. Skipping.")
            continue
            
        password_hash = generate_password_hash('student123')
        first_name = student['name'].split()[0] if student['name'] else 'Student'
        last_name = ' '.join(student['name'].split()[1:]) if student['name'] and len(student['name'].split()) > 1 else ''
        
        try:
            email = student['email'] if student['email'] else f"{username}@example.com"
            cursor.execute('''
                INSERT INTO users (username, password, email, role, first_name, last_name, phone, rfid_uid, assigned_subject)
                VALUES (?, ?, ?, 'Student', ?, ?, ?, ?, 'All')
            ''', (
                username, 
                password_hash, 
                email, 
                first_name, 
                last_name, 
                student['phone'], 
                student['rfid_uid']
            ))
            added_count += 1
            print(f"Added student user: {username} (Password: student123)")
        except sqlite3.IntegrityError as e:
            print(f"Error adding {username} (Might be duplicate email/RFID): {e}")
            
    conn.commit()
    conn.close()
    print(f"\nSuccessfully added {added_count} student accounts.")

if __name__ == "__main__":
    add_student_users()
