"""Unit and integration test suite for HumanVisionMonitor API.

Uses isolated in-memory SQLite database and executes API endpoint handlers
directly to ensure lightning-fast, robust verification across all platforms.
"""

import os  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

# Ensure root is in path
AKAR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AKAR))

os.environ["SECRET_KEY"] = "super-secret-development-key-32bytes-min"

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from starlette.requests import Request  # noqa: E402
from starlette.responses import Response  # noqa: E402
from fastapi import HTTPException  # noqa: E402

from app.db.models import Base, User  # noqa: E402
from api.main import (  # noqa: E402
    _is_trusted_proxy,
    register,
    login,
    read_current_user,
    create_session,
    session_detail,
    delete_session,
    submit_detection,
    list_detections,
    get_settings,
    update_settings,
    report_summary,
    report_export,
    health,
    api_v1_health,
    RegisterPayload,
    LoginPayload,
    CreateSessionPayload,
    SubmitDetectionPayload,
    HeadPose,
)


def create_test_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    SessionMaker = sessionmaker(bind=engine)
    return SessionMaker()


def create_mock_request(user: str = None, client_ip: str = "127.0.0.1"):
    scope = {
        "type": "http",
        "client": (client_ip, 12345),
        "headers": [],
        "method": "POST",
    }
    req = Request(scope)
    req.state.user = user
    return req


def test_health():
    h = health()
    assert h == {"status": "ok"}
    v1 = api_v1_health()
    assert v1 == {"status": "ok"}


def test_trusted_proxy_cidr():
    """Secara default tidak ada proxy yang dipercaya, termasuk loopback."""
    assert _is_trusted_proxy("127.0.0.1") is False
    assert _is_trusted_proxy("172.17.0.4") is False
    assert _is_trusted_proxy("192.168.1.10") is False
    assert _is_trusted_proxy("not-an-ip") is False


def test_auth_and_user():
    db = create_test_db()
    req = create_mock_request(client_ip="192.168.1.10")
    res = Response()

    # 1. Register
    reg_p = RegisterPayload(
        username="tester1",
        email="tester1@example.com",
        password="password123",
    )
    r = register(reg_p, req, res, db)
    assert r.status_code == 201

    # 2. Duplicate registration conflict (409)
    try:
        register(reg_p, req, res, db)
        raise AssertionError("Should raise 409 Conflict")
    except HTTPException as e:
        assert e.status_code == 409

    # 3. Login wrong password (401)
    try:
        login(LoginPayload(identifier="tester1", password="wrong"), req, res, db)
        raise AssertionError("Should raise 401 Unauthorized")
    except HTTPException as e:
        assert e.status_code == 401

    # 4. Login correct credentials (200)
    login_res = login(
        LoginPayload(identifier="tester1", password="password123"), req, res, db
    )
    assert login_res.status_code == 200

    # 5. Read current user
    req_auth = create_mock_request(user="tester1")
    me = read_current_user(req_auth, db)
    assert me["username"] == "tester1"
    assert me["email"] == "tester1@example.com"
    assert me["is_active"] is True


def test_sessions_detection_and_reporting():
    db = create_test_db()
    req_user = create_mock_request(user="researcher", client_ip="192.168.1.20")
    res = Response()

    # Register & Login user
    register(
        RegisterPayload(
            username="researcher", email="res@example.com", password="password123"
        ),
        req_user,
        res,
        db,
    )

    # 1. Create monitoring session
    sess_res = create_session(
        req_user,
        CreateSessionPayload(title="Lab Session 1", description="Eye state evaluation"),
        db,
    )
    sess_id = sess_res.id
    assert sess_id > 0
    assert sess_res.title == "Lab Session 1"

    # 2. Prevent concurrent active session (409 MON_003)
    try:
        create_session(
            req_user,
            CreateSessionPayload(title="Conflicting Session"),
            db,
        )
        raise AssertionError("Should raise 409 for concurrent session")
    except HTTPException as e:
        assert e.status_code == 409

    # 3. Submit detection frames with Expression & Head Pose & EAR
    for seq in range(10):
        # Frame 0-6: open eye, neutral; Frame 7-8: closed eye, smile; Frame 9: squint
        eye = "open" if seq < 7 else ("closed" if seq < 9 else "squint")
        ear = 0.29 if eye == "open" else (0.11 if eye == "closed" else 0.20)
        expr = "neutral" if seq < 7 else "smile"
        det_res = submit_detection(
            req_user,
            SubmitDetectionPayload(
                session_id=sess_id,
                frame_seq=seq,
                eye_state=eye,
                eye_aspect_ratio=ear,
                expression=expr,
                face_detected=True,
                head_pose=HeadPose(yaw=2.0, pitch=1.0, roll=0.0),
            ),
            db,
        )
        assert det_res.frame_seq == seq
        assert det_res.expression == expr
        assert det_res.eye_aspect_ratio == ear

    # 4. List detections for session
    all_dets = list_detections(req_user, sess_id, db)
    assert len(all_dets.results) == 10

    # 5. Session Detail
    detail = session_detail(req_user, sess_id, db)
    assert detail.id == sess_id
    assert detail.end_time is None

    # 6. Report Summary
    summary = report_summary(req_user, session_id=sess_id, db=db)
    assert summary["status"] == "ok"
    assert summary["total_frames"] == 10
    assert summary["eye_states"]["open"] == 7
    assert summary["eye_states"]["closed"] == 2
    assert summary["eye_states"]["squint"] == 1
    assert summary["expressions"]["neutral"] == 7
    assert summary["expressions"]["smile"] == 3
    assert summary["attention_score"] == 70.0  # 7 out of 10 focused frames
    assert summary["average_ear"] > 0

    # 7. Report Export
    exported = report_export(req_user, session_id=sess_id, db=db)
    assert "export_metadata" in exported
    assert exported["summary"]["total_frames"] == 10

    # 8. End / Delete Session
    del_res = delete_session(req_user, sess_id, db)
    assert f"Sesi {sess_id} dihapus" in del_res["detail"]

    # Verify session is ended
    detail_ended = session_detail(req_user, sess_id, db)
    assert detail_ended.end_time is not None


def test_settings_crud():
    db = create_test_db()
    req = create_mock_request(user="admin", client_ip="192.168.1.30")
    res = Response()

    # Seed an admin user so the admin-only update is authorized.
    register(
        RegisterPayload(
            username="admin", email="admin@example.com", password="password123"
        ),
        req,
        res,
        db,
    )
    admin = db.query(User).filter(User.username == "admin").first()
    admin.is_admin = True
    db.commit()

    # 1. Get default settings
    initial = get_settings(req, db)
    assert initial["status"] == "ok"
    assert initial["settings"]["ear_threshold"] == "0.20"
    assert initial["settings"]["yaw_threshold"] == "15.0"

    # 2. Update valid settings (admin)
    updated = update_settings(
        req,
        {
            "ear_threshold": "0.24",
            "yaw_threshold": "20.0",
        },
        db,
    )
    assert updated["settings"]["ear_threshold"] == "0.24"
    assert updated["settings"]["yaw_threshold"] == "20.0"

    # 3. Unknown key ditolak (validasi whitelist)
    try:
        update_settings(req, {"new_custom_setting": "custom_val"}, db)
        raise AssertionError("Unknown setting key should be rejected")
    except HTTPException as e:
        assert e.status_code == 400

    # 4. Non-admin tidak boleh mengubah settings
    req_user = create_mock_request(user="biasa", client_ip="192.168.1.31")
    register(
        RegisterPayload(
            username="biasa", email="biasa@example.com", password="password123"
        ),
        req_user,
        res,
        db,
    )
    try:
        update_settings(req_user, {"ear_threshold": "0.30"}, db)
        raise AssertionError("Non-admin should be forbidden")
    except HTTPException as e:
        assert e.status_code == 403


def main():
    test_health()
    print("OK   test_health")
    test_trusted_proxy_cidr()
    print("OK   test_trusted_proxy_cidr")
    test_auth_and_user()
    print("OK   test_auth_and_user")
    test_sessions_detection_and_reporting()
    print("OK   test_sessions_detection_and_reporting")
    test_settings_crud()
    print("OK   test_settings_crud")
    print("\nAll 5/5 test suites passed successfully!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
