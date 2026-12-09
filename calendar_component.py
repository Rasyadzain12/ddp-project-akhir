from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
import streamlit as st

_SWIPE_CALENDAR = st.components.v1.declare_component(
    "rk_swipe_range_calendar",
    path=str(Path(__file__).parent / "assets" / "range_calendar"),
)


def date_range_calendar(
    *,
    key: str,
    start_date: date,
    end_date: date,
    min_date: date | None = None,
    max_days: int = 14,
    booked_map: dict[str, int] | None = None,
) -> tuple[date, date]:
    """Render kalender rentang tanggal interaktif (klik/swipe) dan kembalikan (start, end)."""
    min_d = min_date or date.today()
    safe_start = max(min_d, start_date)
    safe_end = max(safe_start, end_date)
    if (safe_end - safe_start).days > max_days:
        safe_end = safe_start + timedelta(days=max_days)

    payload = {
        "start": safe_start.isoformat(),
        "end": safe_end.isoformat(),
        "min_date": min_d.isoformat(),
        "today": date.today().isoformat(),
        "max_days": int(max_days),
        "booked_map": booked_map or {},
    }

    result = _SWIPE_CALENDAR(
        key=key,
        data=payload,
        default={"start": safe_start.isoformat(), "end": safe_end.isoformat()},
    )

    selected = getattr(result, "range", None) if result is not None else None
    if selected is None and isinstance(result, dict):
        selected = result

    if isinstance(selected, dict):
        try:
            s = date.fromisoformat(str(selected.get("start", ""))[:10])
            e = date.fromisoformat(str(selected.get("end", ""))[:10])
            return (e, s) if e < s else (s, e)
        except ValueError:
            pass
    return safe_start, safe_end
