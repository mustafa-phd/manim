"""Cinematic real-media compositing facade.

Canonical implementation lives in `components.realmedia` so `components/`
maintains a strict acyclic dependency graph with zero upward root imports.
This root module re-exports the full public API for 100% backward compatibility.
"""
from __future__ import annotations

import os

from components.plates import (
    MASTER_8K_H,
    MASTER_8K_W,
    PREVIEW_HD_H,
    PREVIEW_HD_W,
    box_free_headline,
    box_free_stack,
    box_free_text,
    plate_resolution_for_profile,
    prepare_8k_photo_background,
    prepare_hd_photo_background,
    prepare_photo_background,
    resolve_plate_resolution,
    scrim_for_box_free_text,
)
from components.realmedia import (
    DEFAULT_H,
    DEFAULT_W,
    GAUGE_START,
    GAUGE_SWEEP,
    GRADED,
    INDIGO,
    PEOPLE_DIR,
    PORTRAIT_REGISTRY,
    REAL,
    _arc,
    _assemble,
    _atomic_save,
    _cover,
    _ensure_src_path,
    _gauge_parts,
    _grade,
    _graded_path,
    _load_kufi_pil_font,
    _manim,
    _needle_vertices,
    _open,
    _plate,
    _render_custom_phone_plate,
    _resolve_kufi_font_path,
    _rounded_mask,
    _scrim,
    _shadow_layer,
    _src_stamp,
    _vignette,
    bg,
    card,
    delivery_driver_plate,
    document_real,
    enforce_uniform_portrait_dimensions,
    framed_portrait,
    framed_portrait_pair,
    gauge_angle,
    gauge_dynamic,
    gauge_face_disc,
    gauge_plate,
    gauge_static,
    glow,
    make_clean_indigo_backdrop,
    make_gauge_dynamic,
    phone,
    render_bg_plate,
    render_document_real_plate,
    render_framed_portrait_plate,
    render_glow_plate,
    render_phone_plate,
    resolve_portrait_path,
    split,
)

_PREVIEW_ENV_TOKENS = frozenset({"480p", "hd", "720p", "1280x720", "854x480"})


def render_bg_plate_8k(
    name,
    darken=0.58,
    tint=0.22,
    scrims=(("bottom", 0.85, 0.55), ("top", 0.52, 0.32)),
    *,
    preview: bool = False,
    target_size=None,
):
    """Render a crisp 8K (`7680x4320`) master photographic background plate (or fast HD `1280x720` preview).

    Respects `preview=True` or preview-sized `MANIM_PLATE_RESOLUTION` (e.g. `720p`/`hd`)
    so preview & clip exports stay fast and low-memory while master renders target full 8K.
    """
    if target_size is None:
        env_spec = os.environ.get("MANIM_PLATE_RESOLUTION", "").strip().lower()
        if preview or env_spec in _PREVIEW_ENV_TOKENS:
            target_size = (PREVIEW_HD_W, PREVIEW_HD_H) if preview else env_spec
        else:
            target_size = (MASTER_8K_W, MASTER_8K_H)
    return render_bg_plate(
        name,
        darken=darken,
        tint=tint,
        scrims=scrims,
        target_size=target_size,
    )


def bg_8k(
    name,
    darken=0.58,
    tint=0.22,
    scrims=(("bottom", 0.85, 0.55), ("top", 0.52, 0.32)),
    *,
    preview: bool = False,
    target_size=None,
):
    """Full-bleed graded photographic background plate at 8K (`7680x4320`) or fast HD preview."""
    return _plate(
        render_bg_plate_8k(
            name,
            darken=darken,
            tint=tint,
            scrims=scrims,
            preview=preview,
            target_size=target_size,
        )
    )


def bg_for_profile(
    name,
    profile: str | None = None,
    *,
    preview: bool = False,
    darken=0.58,
    tint=0.22,
    scrims=(("bottom", 0.85, 0.55), ("top", 0.52, 0.32)),
):
    """Full-bleed photographic background plate sized to match a target export profile (e.g. `youtube-8k60`, `preview`)."""
    target_size = plate_resolution_for_profile(profile, preview=preview)
    return bg(
        name,
        darken=darken,
        tint=tint,
        scrims=scrims,
        target_size=target_size,
    )


__all__ = [
    "DEFAULT_H",
    "DEFAULT_W",
    "MASTER_8K_H",
    "MASTER_8K_W",
    "PREVIEW_HD_H",
    "PREVIEW_HD_W",
    "GAUGE_START",
    "GAUGE_SWEEP",
    "GRADED",
    "INDIGO",
    "PEOPLE_DIR",
    "PORTRAIT_REGISTRY",
    "REAL",
    "_arc",
    "_assemble",
    "_atomic_save",
    "_cover",
    "_ensure_src_path",
    "_gauge_parts",
    "_grade",
    "_graded_path",
    "_load_kufi_pil_font",
    "_manim",
    "_needle_vertices",
    "_open",
    "_plate",
    "_render_custom_phone_plate",
    "_resolve_kufi_font_path",
    "_rounded_mask",
    "_scrim",
    "_shadow_layer",
    "_src_stamp",
    "_vignette",
    "bg",
    "bg_8k",
    "bg_for_profile",
    "box_free_headline",
    "box_free_stack",
    "box_free_text",
    "card",
    "delivery_driver_plate",
    "document_real",
    "enforce_uniform_portrait_dimensions",
    "framed_portrait",
    "framed_portrait_pair",
    "gauge_angle",
    "gauge_dynamic",
    "gauge_face_disc",
    "gauge_plate",
    "gauge_static",
    "glow",
    "make_clean_indigo_backdrop",
    "make_gauge_dynamic",
    "phone",
    "plate_resolution_for_profile",
    "prepare_8k_photo_background",
    "prepare_hd_photo_background",
    "prepare_photo_background",
    "render_bg_plate",
    "render_bg_plate_8k",
    "render_document_real_plate",
    "render_framed_portrait_plate",
    "render_glow_plate",
    "render_phone_plate",
    "resolve_plate_resolution",
    "resolve_portrait_path",
    "scrim_for_box_free_text",
    "split",
]
