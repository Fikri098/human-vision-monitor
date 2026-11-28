import requests
import sys

session = requests.Session()
BASE_URL = "http://127.0.0.1:8000"

# Login first
r = session.post(
    f"{BASE_URL}/api/v1/auth/login",
    json={"identifier": "testuser", "password": "password123"},
)
print("login status:", r.status_code)

# Create session
r = session.post(
    f"{BASE_URL}/api/v1/sessions",
    json={"title": "Test Session", "description": "Test description"},
)
print("create session status:", r.status_code, r.json())

session_id = r.json()["id"]

# List sessions
r = session.get(f"{BASE_URL}/api/v1/sessions")
print("list sessions status:", r.status_code, r.json())

# Get session detail
r = session.get(f"{BASE_URL}/api/v1/sessions/{session_id}")
print("session detail status:", r.status_code, r.json())

# Submit detection results
for i in range(5):
    r = session.post(
        f"{BASE_URL}/api/v1/detection-results",
        json={
            "session_id": session_id,
            "frame_seq": i,
            "eye_state": "open" if i % 2 == 0 else "closed",
            "head_pose": {"yaw": 0.1 * i, "pitch": 0.05 * i, "roll": 0.0},
        },
    )
    print(f"detection {i} status:", r.status_code)

# List detections
r = session.get(
    f"{BASE_URL}/api/v1/detection-results", params={"session_id": session_id}
)
print("list detections status:", r.status_code)
print("detections count:", len(r.json()["results"]))

# Try to create another session (should fail with MON_003)
r = session.post(f"{BASE_URL}/api/v1/sessions", json={"title": "Test Session 2"})
print("create second session status:", r.status_code, r.json())

# End session
r = session.delete(f"{BASE_URL}/api/v1/sessions/{session_id}")
print("delete session status:", r.status_code, r.json())

# Verify session is ended
r = session.get(f"{BASE_URL}/api/v1/sessions/{session_id}")
print("session after delete:", r.status_code, r.json())

print("done")
