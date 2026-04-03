import sqlite3
import json

def test_db():
    conn = sqlite3.connect('d:/project file/attendance.db')
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM students")
    rows = cursor.fetchall()
    students = [dict(row) for row in rows]
    print(json.dumps(students, indent=2))
    conn.close()

if __name__ == "__main__":
    test_db()
