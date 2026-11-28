import threading, time, requests, json, sys

sys.path.insert(0, ".")

# Use a session to persist cookies
session = requests.Session()

BASE_URL = "http://127.0.0.1:8000"

# health
r = session.get(f"{BASE_URL}/health")
print("health:", r.json())

# register
r = session.post(
    f"{BASE_URL}/api/v1/auth/register",
    json={
        "username": "testuser",
        "email": "test@example.com",
        "password": "password123",
    },
)
print("register status:", r.status_code, r.json())

# login
r = session.post(
    f"{BASE_URL}/api/v1/auth/login",
    json={"identifier": "testuser", "password": "password123"},
)
print("login status:", r.status_code)
print("cookies after login:", dict(session.cookies))

# me
r = session.get(f"{BASE_URL}/api/v1/users/me")
print("me status:", r.status_code)
print("me body:", r.json())

# refresh
r = session.post(f"{BASE_URL}/api/v1/auth/refresh")
print("refresh status:", r.status_code)
print("cookies after refresh:", dict(session.cookies))

# logout
r = session.post(f"{BASE_URL}/api/v1/auth/logout")
print("logout status:", r.status_code)

print("done")
