"""Unstructured incident text -> StructuredIncidentEvent parser.

Designed so Adaption Labs can be plugged in cleanly once API credentials/model
endpoints are confirmed—preserving credits until then—while offering an exact,
deterministic rule-based extractor out of the box.
"""

from __future__ import annotations

import os
import re
from typing import List, Set

from .models import ShockEvent, StructuredIncidentEvent, SupplyChainNetwork

NODE_ID_PATTERN = re.compile(r"\b([SFWDR]\d{2})\b", re.IGNORECASE)
DAYS_PATTERN = re.compile(r"(\d+)\s*(?:day|days|d)\b", re.IGNORECASE)
PCT_PATTERN = re.compile(r"(\d{1,3})\s*%")

EVENT_KEYWORDS = {
    "facility_fire": ["fire", "blaze", "explosion", "smoke"],
    "port_congestion": ["port", "congestion", "customs", "shipping delay", "blockade"],
    "storm_flood": ["storm", "flood", "cyclone", "hurricane", "weather", "earthquake"],
    "equipment_failure": ["equipment", "breakdown", "outage", "failure", "shutdown", "offline"],
    "power_grid_fault": ["power", "grid", "blackout", "substation"],
    "export_halt": ["export", "sanction", "ban", "strike", "labor"],
}


def parse_incident_text(text: str, network: SupplyChainNetwork) -> StructuredIncidentEvent:
    """Parse incident text using dynamic node ID matching against the active network."""
    valid_map = {n.id.upper(): n.id for n in network.nodes}
    # Match any exact node ID present in the active network (works for custom IDs too!)
    escaped = [re.escape(nid) for nid in sorted(valid_map.keys(), key=len, reverse=True)]
    dyn_pattern = re.compile(r"\b(" + "|".join(escaped) + r")\b", re.IGNORECASE) if escaped else NODE_ID_PATTERN

    raw_matches = [valid_map[m.upper()] for m in dyn_pattern.findall(text) if m.upper() in valid_map]
    # Also handle short numeric forms like "S4" -> "S04" if present
    for short_prefix, short_num in re.findall(r"\b([SFWDR])(\d)\b", text, re.IGNORECASE):
        padded = f"{short_prefix.upper()}0{short_num}"
        if padded in valid_map and valid_map[padded] not in raw_matches:
            raw_matches.append(valid_map[padded])

    seen: List[str] = list(dict.fromkeys(raw_matches))

    # First mentioned node(s) before "affecting/supplies/to" are treated as primary shocks
    split_match = re.split(r"\b(?:suppl(?:y|ies)|affect(?:s|ing)?|impact(?:s|ing)?|feeds?)\b", text, maxsplit=1, flags=re.IGNORECASE)
    primary_candidates = [valid_map[m.upper()] for m in dyn_pattern.findall(split_match[0]) if m.upper() in valid_map]
    for short_prefix, short_num in re.findall(r"\b([SFWDR])(\d)\b", split_match[0], re.IGNORECASE):
        padded = f"{short_prefix.upper()}0{short_num}"
        if padded in valid_map and valid_map[padded] not in primary_candidates:
            primary_candidates.append(valid_map[padded])
    primary: List[str] = list(dict.fromkeys(primary_candidates)) or (seen[:1] if seen else [])
    secondary = [nid for nid in seen if nid not in primary]

    # Event type detection
    lower = text.lower()
    event_type = "disruption"
    for etype, kws in EVENT_KEYWORDS.items():
        if any(kw in lower for kw in kws):
            event_type = etype
            break

    # Duration detection
    days_m = DAYS_PATTERN.search(text)
    duration = max(1, min(30, int(days_m.group(1)))) if days_m else 7

    # Severity detection
    pct_m = PCT_PATTERN.search(text)
    if pct_m:
        severity = max(0.1, min(1.0, int(pct_m.group(1)) / 100.0))
    elif any(w in lower for w in ("disabled", "offline", "halt", "fire", "total", "completely", "shutdown")):
        severity = 0.95
    elif any(w in lower for w in ("degraded", "partial", "delay", "slowdown", "congestion")):
        severity = 0.65
    else:
        severity = 0.85

    adaption_configured = bool(os.getenv("ADAPTION_API_KEY") and os.getenv("ADAPTION_ENDPOINT"))
    backend_note = (
        "Adaption Labs env detected (wire custom adapter call here)."
        if adaption_configured
        else "Deterministic rule parser active (Adaption Labs credits preserved until endpoint is confirmed)."
    )

    return StructuredIncidentEvent(
        raw_text=text,
        affected_node_ids=primary,
        secondary_mentioned_node_ids=secondary,
        severity=round(severity, 2),
        estimated_duration_days=duration,
        event_type=event_type,
        confidence=0.92 if primary else 0.35,
        parser_backend="deterministic-fallback",
        notes=backend_note,
    )


def event_to_shocks(event: StructuredIncidentEvent, start_day: int = 0) -> List[ShockEvent]:
    return [
        ShockEvent(
            node_id=nid,
            severity=event.severity,
            start_day=start_day,
            duration_days=event.estimated_duration_days,
            reason=event.event_type,
        )
        for nid in event.affected_node_ids
    ]
