from __future__ import annotations

from typing import Any, Dict, Mapping, Optional


def _coerce_value(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _fallback_label(identifier: str) -> str:
    if not identifier:
        return "Unknown"
    tail = identifier.rstrip("/").split("/")[-1]
    return tail or identifier


def normalize_dimension_map(values: Mapping[str, Any]) -> Dict[str, float]:
    cleaned = {
        str(key): _coerce_value(value)
        for key, value in values.items()
        if _coerce_value(value) > 0
    }
    total = sum(cleaned.values())
    if total <= 0:
        return {key: 0.0 for key in cleaned}
    return {key: value / total for key, value in cleaned.items()}


def classify_gap_distribution(
    user_values: Mapping[str, Any],
    competitor_values: Mapping[str, Any],
    *,
    labels: Optional[Mapping[str, str]] = None,
    underrepresented_ratio: float = 0.85,
    max_items_per_bucket: int = 15,
) -> Dict[str, Any]:
    labels = labels or {}
    user_totals = {str(key): _coerce_value(value) for key, value in user_values.items()}
    competitor_totals = {
        str(key): _coerce_value(value) for key, value in competitor_values.items()
    }
    user_shares = normalize_dimension_map(user_totals)
    competitor_shares = normalize_dimension_map(competitor_totals)

    items = []
    for identifier in sorted(set(user_totals) | set(competitor_totals)):
        user_value = user_totals.get(identifier, 0.0)
        competitor_value = competitor_totals.get(identifier, 0.0)
        if user_value <= 0 and competitor_value <= 0:
            continue

        user_share = user_shares.get(identifier, 0.0)
        competitor_share = competitor_shares.get(identifier, 0.0)

        if competitor_value > 0 and user_value == 0:
            classification = "missing"
        elif competitor_share > 0 and user_share < competitor_share * underrepresented_ratio:
            classification = "underrepresented"
        else:
            classification = "well_represented"

        items.append(
            {
                "id": identifier,
                "label": labels.get(identifier) or _fallback_label(identifier),
                "user_value": round(user_value, 6),
                "competitor_value": round(competitor_value, 6),
                "user_share": round(user_share, 6),
                "competitor_share": round(competitor_share, 6),
                "delta_value": round(user_value - competitor_value, 6),
                "delta_share": round(user_share - competitor_share, 6),
                "classification": classification,
                "importance": round(max(user_share, competitor_share), 6),
                "gap_score": round(max(competitor_share - user_share, 0.0), 6),
            }
        )

    items.sort(
        key=lambda row: (row["importance"], row["gap_score"], row["competitor_value"]),
        reverse=True,
    )

    missing = [row for row in items if row["classification"] == "missing"]
    underrepresented = [row for row in items if row["classification"] == "underrepresented"]
    well_represented = [row for row in items if row["classification"] == "well_represented"]

    return {
        "items": items,
        "missing": missing[:max_items_per_bucket],
        "underrepresented": underrepresented[:max_items_per_bucket],
        "well_represented": well_represented[:max_items_per_bucket],
        "summary": {
            "missing_count": len(missing),
            "underrepresented_count": len(underrepresented),
            "well_represented_count": len(well_represented),
        },
    }
