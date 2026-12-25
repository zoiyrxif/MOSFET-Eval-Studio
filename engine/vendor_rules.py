"""Per-vendor MOSFET datasheet recognition rule profiles (100% pure local rules, no LLM/API)."""
from __future__ import annotations

import re
from typing import Any

VENDOR_PROFILES: dict[str, dict[str, Any]] = {
    "vishay": {
        "name": "Vishay",
        "unnumbered_caption_cleanup": True,
        "strip_axis_tail_in_caption": True,
        "legacy_black_grid_raster": True,
        "soa_callout_words": r"^(?:limited|rds(?:\(on\))?\*?|thermal|package|bvdss)$",
        "soa_legend_words": r"^(?:rds(?:\(on\))?\*?|limit|limited|thermal|package|bvdss)$",
        "cubic_spline_log_idvg": True,
    },
    "infineon": {
        "name": "Infineon",
        "unnumbered_caption_cleanup": False,
        "strip_axis_tail_in_caption": False,
        "legacy_black_grid_raster": False,
        "soa_callout_words": r"^(?:limited|rds(?:\(on\))?\*?|thermal|package)$",
        "soa_legend_words": r"^(?:rds(?:\(on\))?\*?|limit|limited|thermal|package)$",
        "cubic_spline_log_idvg": True,
    },
    "onsemi": {
        "name": "onsemi",
        "unnumbered_caption_cleanup": False,
        "strip_axis_tail_in_caption": False,
        "legacy_black_grid_raster": False,
        "soa_callout_words": r"^(?:limited|rds(?:\(on\))?\*?|thermal|package)$",
        "soa_legend_words": r"^(?:rds(?:\(on\))?\*?|limit|limited|thermal|package)$",
        "cubic_spline_log_idvg": True,
    },
    "nexperia": {
        "name": "Nexperia",
        "unnumbered_caption_cleanup": False,
        "strip_axis_tail_in_caption": False,
        "legacy_black_grid_raster": False,
        "soa_callout_words": r"^(?:limited|rds(?:\(on\))?\*?|thermal|package)$",
        "soa_legend_words": r"^(?:rds(?:\(on\))?\*?|limit|limited|thermal|package)$",
        "cubic_spline_log_idvg": True,
    },
    "default": {
        "name": "Generic",
        "unnumbered_caption_cleanup": True,
        "strip_axis_tail_in_caption": True,
        "legacy_black_grid_raster": True,
        "soa_callout_words": r"^(?:limited|rds(?:\(on\))?\*?|thermal|package|bvdss)$",
        "soa_legend_words": r"^(?:rds(?:\(on\))?\*?|limit|limited|thermal|package|bvdss)$",
        "cubic_spline_log_idvg": True,
    },
}


def detect_vendor_key(page0_text: str = "", vendor_hint: str = "") -> str:
    """Detect normalized vendor profile key from hint or page-1 text."""
    blob = f"{vendor_hint} {page0_text[:2500]}".lower()
    if any(k in blob for k in ("vishay", "siliconix", "powerpak")):
        return "vishay"
    if any(k in blob for k in ("infineon", "optimos", "coolmos", "strongirfet")):
        return "infineon"
    if any(k in blob for k in ("onsemi", "on semiconductor", "fairchild", "superfet", "powerTrench".lower())):
        return "onsemi"
    if any(k in blob for k in ("nexperia", "nxp", "nextpower", "lfpak", "ccpak")):
        return "nexperia"
    return "default"


def get_vendor_profile(vendor_key: str) -> dict[str, Any]:
    return VENDOR_PROFILES.get((vendor_key or "").lower(), VENDOR_PROFILES["default"])


def clean_unnumbered_caption(title: str, profile: dict[str, Any]) -> str:
    """Clean unnumbered plot titles (e.g. Vishay Siliconix stray rotated prefixes, '2nd line', trailing axis labels)."""
    if not title:
        return title
    out = title.strip()
    if profile.get("unnumbered_caption_cleanup", True):
        out = re.sub(r"^(?:[A-Za-z]\s+){2,}(?=[A-Z][a-z]{2,})", "", out).strip()
        out = re.sub(r"\b2nd\s+line\b", "", out, flags=re.I).strip()
        out = re.sub(r"\s+(?:[-+]?\d+(?:\.\d+)?(?:\s+|$)){3,}.*$", "", out).strip()
    if profile.get("strip_axis_tail_in_caption", True):
        # Strip trailing X-axis titles / footnote lines merged onto unnumbered captions (e.g. 'Safe Operating Area VDS - ...')
        out = re.sub(
            r"\s+(?:V[DG]S|I[DS]|T[JCA]|Q[g]|Time|Square\s+Wave)\s*[-–—]\s*.*$",
            "",
            out,
            flags=re.I,
        ).strip()
        out = re.sub(r"\s*\*\s*VGS\s*>.*$", "", out, flags=re.I).strip()
    return out
