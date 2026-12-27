"""Zero-import-I/O facade re-exporting root `realmedia` plate & gauge helpers.

Directory creation for `assets/real/graded/` is strictly deferred to runtime
plate-writing functions (never executed on module import).
"""
from realmedia import (  # noqa: F401
    GAUGE_START,
    GAUGE_SWEEP,
    GRADED,
    INDIGO,
    REAL,
    bg,
    card,
    delivery_driver_plate,
    document_real,
    gauge_angle,
    gauge_dynamic,
    gauge_face_disc,
    gauge_plate,
    gauge_static,
    glow,
    make_gauge_dynamic,
    phone,
    render_bg_plate,
    render_document_real_plate,
    render_glow_plate,
    render_phone_plate,
    split,
)

__all__ = [
    "REAL",
    "GRADED",
    "INDIGO",
    "GAUGE_SWEEP",
    "GAUGE_START",
    "render_bg_plate",
    "bg",
    "gauge_plate",
    "card",
    "render_glow_plate",
    "glow",
    "split",
    "render_phone_plate",
    "phone",
    "render_document_real_plate",
    "document_real",
    "delivery_driver_plate",
    "gauge_angle",
    "gauge_static",
    "gauge_dynamic",
    "make_gauge_dynamic",
    "gauge_face_disc",
]
