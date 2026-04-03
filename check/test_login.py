import requests
import json

# Test login
url = "http://127.0.0.1:5000/api/login"

# Test admin login
admin_data = {
    "username": "admin",
    "password": "admin123"
}

try:
    response = requests.post(url, json=admin_data)
    print("Admin Login Test:")
    print(f"Status Code: {response.status_code}")
    print(f"Response: {response.json()}")
    
    if response.status_code == 200:
        print("✅ Admin login successful!")
    else:
        print("❌ Admin login failed!")
        
    # Test teacher login
    teacher_data = {
        "username": "teacher", 
        "password": "teacher123"
    }
    
    response = requests.post(url, json=teacher_data)
    print("\nTeacher Login Test:")
    print(f"Status Code: {response.status_code}")
    print(f"Response: {response.json()}")
    
    if response.status_code == 200:
        print("✅ Teacher login successful!")
    else:
        print("❌ Teacher login failed!")
        
except Exception as e:
    print(f"Error: {e}")
    print("Make sure the Flask server is running on http://127.0.0.1:5000")
