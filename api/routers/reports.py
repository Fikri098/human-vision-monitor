"""Endpoint laporan ringkasan dan ekspor (BAB VI 6.1 & 6.2)."""

from __future__ import annotations

import datetime
import io
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session as OrmSession

from app.db.database import get_db
from app.db.models import DetectionResult, Session, DrowsinessEvent

from ..core import get_user_db

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.platypus import (
        SimpleDocTemplate,
        Paragraph,
        Spacer,
        Table,
        TableStyle,
    )
    from reportlab.lib.styles import getSampleStyleSheet

    REPORTLAB_AVAILABLE = True
except Exception:  # pragma: no cover
    REPORTLAB_AVAILABLE = False

router = APIRouter()


def validasi_rentang_tanggal(
    start_date: Optional[str], end_date: Optional[str]
) -> tuple[datetime.date | None, datetime.date | None] | None:
    """Validasi filter periode sebelum dipakai query database.

    Mengizinkan filter satu sisi (hanya ``start_date`` atau ``end_date``).
    Returns tuple ``(mulai, akhir)`` jika minimal satu filter diisi, atau None.
    """
    if not start_date and not end_date:
        return None
    try:
        mulai = datetime.date.fromisoformat(start_date) if start_date else None
        akhir = datetime.date.fromisoformat(end_date) if end_date else None
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail="Format tanggal harus YYYY-MM-DD",
            headers={"X-Error-Code": "BAD_REQUEST"},
        ) from exc
    if mulai is not None and akhir is not None and mulai > akhir:
        raise HTTPException(
            status_code=400,
            detail="Tanggal mulai tidak boleh setelah tanggal akhir",
            headers={"X-Error-Code": "BAD_REQUEST"},
        )
    return (mulai, akhir)


@router.get("/api/v1/report/summary")
def report_summary(
    request: Request,
    session_id: Optional[int] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    db: OrmSession = Depends(get_db),
):
    user = getattr(request.state, "user", None)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")

    parsed = validasi_rentang_tanggal(start_date, end_date)
    db_user = get_user_db(user, db)

    # Filter sessions owned by user
    query = db.query(Session).filter(Session.owner_id == db_user.id)
    if session_id:
        query = query.filter(Session.id == session_id)
    if parsed:
        mulai_date, akhir_date = parsed
        # Gunakan compare dengan tanggal penuh: mulai hari mulai sampai akhir hari
        if mulai_date is not None:
            query = query.filter(
                Session.start_time
                >= datetime.datetime.combine(mulai_date, datetime.time.min)
            )
        if akhir_date is not None:
            query = query.filter(
                Session.start_time
                <= datetime.datetime.combine(akhir_date, datetime.time.max)
            )

    sessions = query.all()
    session_ids = [s.id for s in sessions]

    if not session_ids:
        return {
            "status": "ok",
            "total_sessions": 0,
            "total_frames": 0,
            "attention_score": 0.0,
            "eye_states": {"open": 0, "closed": 0, "squint": 0},
            "expressions": {},
            "head_pose_avg": {"yaw": 0.0, "pitch": 0.0, "roll": 0.0},
            "sessions": [],
        }

    detections = (
        db.query(DetectionResult)
        .filter(DetectionResult.session_id.in_(session_ids))
        .all()
    )

    total_frames = len(detections)
    eye_counts = {"open": 0, "closed": 0, "squint": 0}
    expr_counts: dict[str, int] = {}
    sum_ear = 0.0
    valid_ear_count = 0
    sum_yaw = 0.0
    sum_pitch = 0.0
    sum_roll = 0.0
    valid_pose_count = 0
    focused_frames = 0

    for d in detections:
        # Eye state
        state = d.eye_state or "open"
        eye_counts[state] = eye_counts.get(state, 0) + 1

        # EAR
        if d.eye_aspect_ratio is not None:
            sum_ear += d.eye_aspect_ratio
            valid_ear_count += 1

        # Expression
        expr = d.expression or "neutral"
        expr_counts[expr] = expr_counts.get(expr, 0) + 1

        # Head pose
        pitch = d.head_pitch
        yaw = d.head_yaw
        roll = d.head_roll
        if d.head_pose and isinstance(d.head_pose, dict):
            if pitch is None:
                pitch = d.head_pose.get("pitch")
            if yaw is None:
                yaw = d.head_pose.get("yaw")
            if roll is None:
                roll = d.head_pose.get("roll")

        if yaw is not None and pitch is not None and roll is not None:
            sum_yaw += yaw
            sum_pitch += pitch
            sum_roll += roll
            valid_pose_count += 1

            # Focus condition: wajah terdeteksi, mata terbuka, dan kepala dalam
            # rentang netral (yaw <= 15 derajat, pitch -10..+15 derajat).
            # Selaras dengan definisi FR-020 dan penghitungan di sisi klien.
            wajah_terdeteksi = d.face_detected is not False
            if (
                wajah_terdeteksi
                and state == "open"
                and abs(yaw) <= 15.0
                and -10.0 <= pitch <= 15.0
            ):
                focused_frames += 1

    attention_score = (
        round((focused_frames / total_frames) * 100, 1) if total_frames > 0 else 0.0
    )
    avg_ear = round(sum_ear / valid_ear_count, 3) if valid_ear_count > 0 else 0.0

    eye_percentages = {}
    for k, v in eye_counts.items():
        eye_percentages[k] = (
            round((v / total_frames) * 100, 1) if total_frames > 0 else 0.0
        )

    expr_percentages = {}
    for k, v in expr_counts.items():
        expr_percentages[k] = (
            round((v / total_frames) * 100, 1) if total_frames > 0 else 0.0
        )

    # Drowsiness events count
    drowsiness_events = (
        db.query(DrowsinessEvent)
        .filter(DrowsinessEvent.session_id.in_(session_ids))
        .all()
    )
    drowsiness_level_counts: dict[str, int] = {"NORMAL": 0, "WARN": 0, "ALARM": 0}
    drowsiness_acknowledged = 0
    for e in drowsiness_events:
        drowsiness_level_counts[e.level] = drowsiness_level_counts.get(e.level, 0) + 1
        if e.acknowledged:
            drowsiness_acknowledged += 1

    return {
        "status": "ok",
        "total_sessions": len(sessions),
        "total_frames": total_frames,
        "attention_score": attention_score,
        "average_ear": avg_ear,
        "eye_states": eye_counts,
        "eye_percentages": eye_percentages,
        "expressions": expr_counts,
        "expression_percentages": expr_percentages,
        "head_pose_avg": {
            "yaw": (
                round(sum_yaw / valid_pose_count, 2) if valid_pose_count > 0 else 0.0
            ),
            "pitch": (
                round(sum_pitch / valid_pose_count, 2) if valid_pose_count > 0 else 0.0
            ),
            "roll": (
                round(sum_roll / valid_pose_count, 2) if valid_pose_count > 0 else 0.0
            ),
        },
        "drowsiness_events": {
            "total": len(drowsiness_events),
            "level_counts": drowsiness_level_counts,
            "acknowledged": drowsiness_acknowledged,
        },
        "sessions": [
            {
                "id": s.id,
                "title": s.title,
                "start_time": s.start_time.isoformat() if s.start_time else "",
                "end_time": s.end_time.isoformat() if s.end_time else None,
            }
            for s in sessions
        ],
    }


@router.get("/api/v1/report/export")
def report_export(
    request: Request,
    session_id: Optional[int] = None,
    format: str = "json",
    db: OrmSession = Depends(get_db),
):
    summary = report_summary(request, session_id=session_id, db=db)
    user = getattr(request.state, "user", None)

    if format.lower() == "pdf":
        if not REPORTLAB_AVAILABLE:
            raise HTTPException(status_code=501, detail="PDF export not available")
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4)
        styles = getSampleStyleSheet()
        story = []
        story.append(
            Paragraph("HumanVisionMonitor - Laporan Monitoring", styles["Title"])
        )
        story.append(Spacer(1, 12))
        story.append(
            Paragraph(
                f"Generated by: {user} | {datetime.datetime.now(datetime.timezone.utc).isoformat()}",
                styles["Normal"],
            )
        )
        story.append(Spacer(1, 12))

        data = [
            ["Metric", "Value"],
            ["Total Sessions", str(summary.get("total_sessions", 0))],
            ["Total Frames", str(summary.get("total_frames", 0))],
            ["Attention Score", f"{summary.get('attention_score', 0)}%"],
            ["Average EAR", str(summary.get("average_ear", 0))],
        ]
        t = Table(data, colWidths=[200, 200])
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ]
            )
        )
        story.append(t)
        story.append(Spacer(1, 12))

        # Eye states
        story.append(Paragraph("Distribusi Status Mata", styles["Heading2"]))
        eye = summary.get("eye_percentages", {}) or {}
        eye_data = [["State", "Percent"]] + [[k, f"{v}%"] for k, v in eye.items()]
        if len(eye_data) > 1:
            et = Table(eye_data, colWidths=[200, 200])
            et.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey)]))
            story.append(et)

        story.append(Spacer(1, 12))
        story.append(Paragraph("Distribusi Ekspresi", styles["Heading2"]))
        expr = summary.get("expression_percentages", {}) or {}
        expr_data = [["Expression", "Percent"]] + [
            [k, f"{v}%"] for k, v in expr.items()
        ]
        if len(expr_data) > 1:
            xt = Table(expr_data, colWidths=[200, 200])
            xt.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey)]))
            story.append(xt)

        # Insiden Ketertutupan Mata
        story.append(Spacer(1, 12))
        story.append(Paragraph("Insiden Ketertutupan Mata", styles["Heading2"]))
        ds = summary.get("drowsiness_events", {}) or {}
        dd = [["Level", "Count"]] + [
            [k, str(v)] for k, v in ds.get("level_counts", {}).items()
        ]
        if len(dd) > 1:
            dt = Table(dd, colWidths=[200, 200])
            dt.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey)]))
            story.append(dt)
        story.append(Paragraph(f"Total Events: {ds.get('total', 0)}", styles["Normal"]))
        story.append(
            Paragraph(
                f"Terdaftar sebagai Diawasi: {ds.get('acknowledged', 0)}",
                styles["Normal"],
            )
        )

        doc.build(story)
        buffer.seek(0)
        from fastapi.responses import Response as FastAPIResponse

        return FastAPIResponse(
            content=buffer.getvalue(),
            media_type="application/pdf",
            headers={"Content-Disposition": "attachment; filename=HVM_Report.pdf"},
        )

    return {
        "export_metadata": {
            "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "generated_by": user,
            "format": format,
        },
        "summary": summary,
    }


__all__ = ["router", "report_summary", "report_export"]
