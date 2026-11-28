import os  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

AKAR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AKAR))
os.environ["SECRET_KEY"] = "super-secret-development-key-32bytes-min"

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from starlette.requests import Request  # noqa: E402
from starlette.responses import Response  # noqa: E402

from app.db.models import Base  # noqa: E402
from api.main import (  # noqa: E402
    register,
    create_session,
    submit_detection,
    report_export,
)
from api.schemas import (  # noqa: E402
    RegisterPayload,
    CreateSessionPayload,
    SubmitDetectionPayload,
    HeadPose,
)

engine = create_engine("sqlite:///:memory:")
Base.metadata.create_all(bind=engine)
SM = sessionmaker(bind=engine)


def mkreq(user=None, ip="127.0.0.1"):
    scope = {"type": "http", "client": (ip, 12345), "headers": [], "method": "GET"}
    r = Request(scope)
    r.state.user = user
    return r


def main():
    db = SM()
    res = Response()
    register(
        RegisterPayload(username="user1", email="u1@x.com", password="password123"),
        mkreq(ip="10.0.0.1"),
        res,
        db,
    )
    sess = create_session(mkreq(user="user1"), CreateSessionPayload(title="S1"), db)
    for seq in range(5):
        submit_detection(
            mkreq(user="user1"),
            SubmitDetectionPayload(
                session_id=sess.id,
                frame_seq=seq,
                eye_state="open",
                eye_aspect_ratio=0.3,
                expression="neutral",
                head_pose=HeadPose(yaw=1.0, pitch=1.0, roll=0.0),
            ),
            db,
        )
    r = report_export(mkreq(user="user1"), session_id=sess.id, format="pdf", db=db)
    assert r.media_type == "application/pdf"
    assert len(r.body) > 100
    print("OK PDF export, bytes:", len(r.body))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
