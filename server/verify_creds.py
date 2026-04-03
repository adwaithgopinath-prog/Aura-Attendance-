import sqlite3
import os
from werkzeug.security import check_password_hash

# Path to database
base_dir = os.path.dirname(os.path.abspath(__file__))
db_path = os.path.join(os.path.dirname(base_dir), 'attendance.db')

def verify_credentials():
    if not os.path.exists(db_path):
        print(f"Error: Database not found at {db_path}")
        return

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    try:
        cursor.execute("SELECT username, password, role FROM users WHERE status = 'Active'")
        users = cursor.fetchall()
        
        print(f"Found {len(users)} active users.\n")
        
        # Passwords to test
        test_passwords = ['admin123', 'teacher123', 'admin', 'teacher', 'admin@123', 'teacher@123', 'password', 'aura123', '123456']
        
        results = []
        for user in users:
            username = user['username']
            hashed_pw = user['password']
            role = user['role']
            
            verified_password = None
            for pw in test_passwords:
                if check_password_hash(hashed_pw, pw):
                    verified_password = pw
                    break
            
            results.append({
                'username': username,
                'role': role,
                'password': verified_password or "[UNABLE TO VERIFY - UNKNOWN HASH]"
            })
            
        return results
    except Exception as e:
        print(f"Error checking database: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    creds = verify_credentials()
    if creds:
        print("VERIFIED_START")
        for c in creds:
            print(f"USER_DATA: {c['username']} | {c['role']} | {c['password']}")
        print("VERIFIED_END")
