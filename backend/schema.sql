-- Create Database
CREATE DATABASE IF NOT EXISTS smart_attendance;
USE smart_attendance;

-- Students Table
CREATE TABLE IF NOT EXISTS students (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    rfid_uid VARCHAR(20) UNIQUE NOT NULL,
    department VARCHAR(50) DEFAULT 'ENTC',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Attendance Table
CREATE TABLE IF NOT EXISTS attendance (
    id INT AUTO_INCREMENT PRIMARY KEY,
    student_id INT,
    scan_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    status ENUM('Present', 'Late') DEFAULT 'Present',
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
);

-- Sample Data
INSERT INTO students (name, rfid_uid, department) VALUES 
('Adwaith Gopinath', 'A3B2C1D0', 'ENTC'),
('Diksha Srivastava', 'A3B2C1D1', 'ENTC'),

