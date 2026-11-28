from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    DateTime,
    ForeignKey,
    JSON,
    Boolean,
    UniqueConstraint,
    Index,
    func,
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    email = Column(String(100), unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    is_active = Column(Boolean, default=True)
    is_admin = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, server_default=func.now())

    sessions = relationship("Session", back_populates="owner")


class Session(Base):
    __tablename__ = "sessions"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=True)
    description = Column(String, nullable=True)
    start_time = Column(DateTime, server_default=func.now())
    end_time = Column(DateTime, nullable=True)

    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    owner = relationship("User", back_populates="sessions")

    detection_results = relationship(
        "DetectionResult", back_populates="session", cascade="all, delete-orphan"
    )
    monitoring_logs = relationship(
        "MonitoringLog", back_populates="session", cascade="all, delete-orphan"
    )
    drowsiness_events = relationship(
        "DrowsinessEvent", back_populates="session", cascade="all, delete-orphan"
    )


class DetectionResult(Base):
    __tablename__ = "detection_results"
    # Satu frame hanya boleh tercatat satu kali per sesi. Batasan di level
    # database menjadi jaring pengaman terakhir bila klien mengirim ulang
    # frame yang sama setelah reconnect.
    __table_args__ = (
        UniqueConstraint("session_id", "frame_seq", name="uq_detection_session_seq"),
        # Detail sesi selalu diurutkan berdasarkan waktu; indeks komposit ini
        # menghindari full-table scan saat riwayat deteksi bertambah.
        Index("idx_detection_session_ts", "session_id", "captured_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(
        Integer, ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False
    )
    frame_seq = Column(Integer, nullable=False)
    face_detected = Column(Boolean, default=True)
    eye_state = Column(String(20), nullable=True)  # open, closed, squint
    eye_aspect_ratio = Column(Float, nullable=True)
    expression = Column(
        String(20), nullable=True
    )  # neutral, smile, surprised, angry, etc.
    expression_confidence = Column(Float, nullable=True)
    head_pose = Column(JSON, nullable=True)  # {"yaw": ..., "pitch": ..., "roll": ...}
    head_pitch = Column(Float, nullable=True)
    head_yaw = Column(Float, nullable=True)
    head_roll = Column(Float, nullable=True)
    captured_at = Column(DateTime, server_default=func.now())

    session = relationship("Session", back_populates="detection_results")


class MonitoringLog(Base):
    __tablename__ = "monitoring_logs"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(
        Integer, ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False
    )
    timestamp = Column(DateTime, server_default=func.now())
    # optional raw data (e.g., landmark json) – kept light
    data = Column(JSON, nullable=True)

    session = relationship("Session", back_populates="monitoring_logs")


class SystemSetting(Base):
    __tablename__ = "system_settings"

    id = Column(Integer, primary_key=True, index=True)
    setting_key = Column(String(100), unique=True, index=True, nullable=False)
    setting_value = Column(String, nullable=False)
    setting_type = Column(
        String(20), nullable=False, default="string"
    )  # string, integer, float, boolean, json
    description = Column(String, nullable=True)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class AdminAuditLog(Base):
    __tablename__ = "admin_audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    admin_username = Column(String(50), nullable=False, index=True)
    action = Column(String(50), nullable=False)
    target_type = Column(String(50), nullable=True)
    target_id = Column(Integer, nullable=True)
    details = Column(JSON, nullable=True)
    ip_address = Column(String(64), nullable=True)
    created_at = Column(DateTime, server_default=func.now())


class RevokedToken(Base):
    __tablename__ = "revoked_tokens"

    id = Column(Integer, primary_key=True, index=True)
    token_jti = Column(String, unique=True, index=True, nullable=False)
    revoked_at = Column(DateTime, server_default=func.now())
    expires_at = Column(DateTime, nullable=False)


class DrowsinessEvent(Base):
    __tablename__ = "drowsiness_events"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(
        Integer, ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False
    )
    event_type = Column(String(10), nullable=False)  # NORMAL | WARN | ALARM
    level = Column(String(10), nullable=False)  # NORMAL | WARN | ALARM
    started_at = Column(DateTime, nullable=False, server_default=func.now())
    ended_at = Column(DateTime, nullable=True)
    duration_ms = Column(Integer, nullable=True)
    ear = Column(Float, nullable=True)
    ear_min = Column(Float, nullable=True)
    yaw = Column(Float, nullable=True)
    pitch = Column(Float, nullable=True)
    acknowledged = Column(Boolean, nullable=False, server_default=func.false())
    created_at = Column(DateTime, server_default=func.now())

    session = relationship("Session", back_populates="drowsiness_events")
