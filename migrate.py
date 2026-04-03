import sqlite3
import os
try:
    import mysql.connector
    from db_config import DB_CONFIG, USE_SQLITE
except ImportError:
    USE_SQLITE = True

DB_NAME = 'attendance.db'

def migrate_sqlite():
    if not os.path.exists(DB_NAME):
        print("SQLite DB does not exist, skipping migration.")
        return

    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    # 1. Update Attendance Table (Recreate method for TIMESTAMP default)
    cursor.execute("PRAGMA table_info(attendance)")
    columns = [col[1] for col in cursor.fetchall()]
    
    required_attendance = ['subject', 'scan_date', 'scan_time', 'scan_timestamp']
    missing_attendance = [col for col in required_attendance if col not in columns]
    
    if missing_attendance:
        print(f"Migrating attendance table... Missing: {missing_attendance}")
        try:
            conn.execute("BEGIN TRANSACTION")
            # Rename old table
            cursor.execute("ALTER TABLE attendance RENAME TO attendance_old")
            
            # Create new table with correct schema
            cursor.execute('''
                CREATE TABLE attendance (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id INTEGER,
                    subject TEXT DEFAULT 'General',
                    scan_date DATE DEFAULT (DATE('now')),
                    scan_time TIME DEFAULT (TIME('now')),
                    scan_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    status TEXT DEFAULT 'Present',
                    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
                )
            ''')
            
            # Copy data
            # Check which columns exist in old table to map them
            common_cols = [c for c in columns if c in ['id', 'student_id', 'status']]
            # We can also migrate existing separate date/time if provided, or default them
            # Since strict mapping is hard, we'll map common ones and default the rest
            
            old_cols_str = ", ".join(common_cols)
            new_cols_str = ", ".join(common_cols)
            
            # If 'subject' exists in old (from partial migration), include it
            if 'subject' in columns:
                old_cols_str += ", subject"
                new_cols_str += ", subject"
            
            # If 'scan_timestamp' exists etc
            if 'scan_date' in columns:
                old_cols_str += ", scan_date"
                new_cols_str += ", scan_date"
            if 'scan_time' in columns:
                old_cols_str += ", scan_time"
                new_cols_str += ", scan_time"

            if old_cols_str:
                cursor.execute(f"INSERT INTO attendance ({new_cols_str}) SELECT {old_cols_str} FROM attendance_old")
            
            cursor.execute("DROP TABLE attendance_old")
            conn.commit()
            print("Attendance table migrated successfully.")
        except Exception as e:
            conn.rollback()
            print(f"Attendance migration failed: {e}")
            # Try to restore if possible, but transaction rollback should handle it

    # 2. Update Students Table (ALTER TABLE is fine for text columns)
    cursor.execute("PRAGMA table_info(students)")
    stu_columns = [col[1] for col in cursor.fetchall()]
    
    if 'photo_url' not in stu_columns:
        print("Adding photo_url to students...")
        cursor.execute("ALTER TABLE students ADD COLUMN photo_url TEXT")
    if 'status' not in stu_columns:
        print("Adding status to students...")
        cursor.execute("ALTER TABLE students ADD COLUMN status TEXT DEFAULT 'Active'")
        
    # 3. Users Table (for Admin/Teacher Login)
    cursor.execute("PRAGMA table_info(users)")
    users_exists = len(cursor.fetchall()) > 0
    
    if not users_exists:
        print("Creating users table...")
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                role TEXT DEFAULT 'Admin'
            )
        ''')
        # Default Admin: admin / admin123
        # In production, use hashed passwords! For simplicity here, we'll store simple hash or text depending on libraries.
        # We will use werkzeug in app.py, so let's insert a known hash or handle it in app.py init.
        # For this migration, we just create the table. App.py init_db can handle seeding.
    
    conn.commit()
    conn.close()
    print("SQLite migration check complete.")

def migrate_mysql():
    try:
        conn = mysql.connector.connect(
            host=DB_CONFIG['host'],
            user=DB_CONFIG['user'],
            password=DB_CONFIG['password'],
            database=DB_CONFIG['database']
        )
        cursor = conn.cursor()
        print("MySQL connection successful, ensuring schema is up to date...")
        
        # Check users table
        cursor.execute("SHOW TABLES LIKE 'users'")
        if not cursor.fetchone():
            print("Creating users table in MySQL...")
            cursor.execute('''
                CREATE TABLE users (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    username VARCHAR(50) UNIQUE NOT NULL,
                    password VARCHAR(255) NOT NULL,
                    role VARCHAR(20) DEFAULT 'Admin'
                )
            ''')
            
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"MySQL Migration Error: {e}")

if __name__ == "__main__":
    if USE_SQLITE:
        migrate_sqlite()
    else:
        migrate_mysql()

