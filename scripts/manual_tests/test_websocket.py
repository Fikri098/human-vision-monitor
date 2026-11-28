import asyncio
import websockets
import json
import requests

BASE_URL = "http://127.0.0.1:8000"
WS_URL = "ws://127.0.0.1:8000/ws/detection"


async def test_websocket():
    # First, login to get cookies
    session = requests.Session()
    r = session.post(
        f"{BASE_URL}/api/v1/auth/login",
        json={"identifier": "testuser", "password": "password123"},
    )
    print("login status:", r.status_code)

    # Check for active session and end it
    r = session.get(f"{BASE_URL}/api/v1/sessions")
    if r.status_code == 200:
        for s in r.json()["sessions"]:
            if s["end_time"] is None:
                print(f'Ending active session {s["id"]}')
                session.delete(f'{BASE_URL}/api/v1/sessions/{s["id"]}')

    # Create a session
    r = session.post(f"{BASE_URL}/api/v1/sessions", json={"title": "WS Test Session"})
    print("create session:", r.json())
    if r.status_code != 200:
        print("Failed to create session")
        return
    session_id = r.json()["id"]

    # Get cookies for websocket
    cookies = session.cookies
    cookie_header = "; ".join([f"{c.name}={c.value}" for c in cookies])

    # Connect to websocket
    uri = f"{WS_URL}"

    async with websockets.connect(
        uri, additional_headers={"Cookie": cookie_header}
    ) as websocket:
        print("Connected to WebSocket")

        # Send init message
        await websocket.send(json.dumps({"type": "init", "session_id": session_id}))
        response = await websocket.recv()
        print("Init response:", response)

        # Send detection messages
        for i in range(5):
            msg = {
                "type": "detection",
                "session_id": session_id,
                "frame_seq": i,
                "eye_state": "open" if i % 2 == 0 else "closed",
                "head_pose": {"yaw": 0.1 * i, "pitch": 0.05 * i, "roll": 0.0},
            }
            await websocket.send(json.dumps(msg))
            response = await websocket.recv()
            print(f"Detection {i} ack:", response)

        # Test heartbeat - wait for ping
        print("Waiting for ping...")
        try:
            response = await asyncio.wait_for(websocket.recv(), timeout=35)
            print("Received:", response)
            msg = json.loads(response)
            if msg.get("type") == "ping":
                # Respond with pong
                await websocket.send(json.dumps({"type": "pong"}))
                print("Sent pong")
        except asyncio.TimeoutError:
            print("No ping received within timeout")

        # Test buffered_data (simulate reconnect)
        buffered_msg = {
            "type": "buffered_data",
            "detections": [
                {
                    "frame_seq": 10,
                    "eye_state": "open",
                    "head_pose": {"yaw": 1.0, "pitch": 0.5, "roll": 0.0},
                },
                {
                    "frame_seq": 11,
                    "eye_state": "closed",
                    "head_pose": {"yaw": 1.1, "pitch": 0.6, "roll": 0.0},
                },
            ],
        }
        await websocket.send(json.dumps(buffered_msg))
        response = await websocket.recv()
        print("Buffered data ack:", response)

        # Close connection
        await websocket.close()
        print("WebSocket closed")

    # Verify detections were saved
    r = session.get(
        f"{BASE_URL}/api/v1/detection-results", params={"session_id": session_id}
    )
    print("Total detections saved:", len(r.json()["results"]))

    # Clean up - end session
    r = session.delete(f"{BASE_URL}/api/v1/sessions/{session_id}")
    print("Session ended:", r.status_code)


if __name__ == "__main__":
    asyncio.run(test_websocket())
