"""Versioned questionnaire bands and deterministic representative values."""

RANGES = {
    "investment_experience_years": [("0-1", 0, 1), ("1-3", 1, 3), ("3-5", 3, 5), ("5-10", 5, 10), ("10-20", 10, 20), ("20-80", 20, 80)],
    "annual_income_hkd": [("0-25000", 1, 25000), ("25000-50000", 25000, 50000), ("50000-100000", 50000, 100000), ("100000-200000", 100000, 200000), ("200000-500000", 200000, 500000), ("500000-1000000", 500000, 1000000), ("1000000+", 1000000, 2000000)],
    "emergency_fund_months": [("0-1", 0, 1), ("1-3", 1, 3), ("3-6", 3, 6), ("6-12", 6, 12), ("12-24", 12, 24), ("24+", 24, 36)],
    "cash_needed_within_12_months_hkd": [("0", 0, 0), ("1-5000", 1, 5000), ("5000-20000", 5000, 20000), ("20000-50000", 20000, 50000), ("50000-100000", 50000, 100000), ("100000-250000", 100000, 250000), ("250000+", 250000, 500000)],
    "investable_amount_hkd": [("0-50000", 0, 50000), ("50000-200000", 50000, 200000), ("200000-500000", 200000, 500000), ("500000-1000000", 500000, 1000000), ("1000000-3000000", 1000000, 3000000), ("3000000-5000000", 3000000, 5000000), ("5000000+", 5000000, 6000000)],
    "horizon_years": [("0-1", 0.1, 1), ("1-3", 1, 3), ("3-5", 3, 5), ("5-10", 5, 10), ("10+", 10, 20)],
    "max_acceptable_loss_pct": [("0", 0, 0), ("1-5", 1, 5), ("5-10", 5, 10), ("10-20", 10, 20), ("20-35", 20, 35), ("35-50", 35, 50), ("50-100", 50, 100)],
    "target_return_pct": [("0-5", 0, 5), ("5-10", 5, 10), ("10-15", 10, 15), ("15-25", 15, 25), ("25+", 25, 50)],
}

RANGES["annual_income_hkd"] = [
    ("0-100000", 1, 100000), ("100000-200000", 100000, 200000),
    ("200000-300000", 200000, 300000), ("300000-500000", 300000, 500000),
    ("500000-750000", 500000, 750000), ("750000-1000000", 750000, 1000000),
    ("1000000-2000000", 1000000, 2000000), ("2000000-3000000", 2000000, 3000000),
    ("3000000+", 3000000, 4000000),
]

# Bands used by profiles created before the HKD investment-amount questionnaire
# was widened. They remain readable for backward compatibility, but are not
# exposed by the current questionnaire options.
LEGACY_INVESTABLE_BANDS = {
    "1-5000": ("1-5000", 1, 5000),
    "5000-20000": ("5000-20000", 5000, 20000),
    "20000-50000": ("20000-50000", 20000, 50000),
    "50000-100000": ("50000-100000", 50000, 100000),
    "100000-250000": ("100000-250000", 100000, 250000),
    "250000-1000000": ("250000-1000000", 250000, 1000000),
    "1000000+": ("1000000+", 1000000, 2000000),
}


def options(field: str) -> list[dict[str, str]]:
    def amount(number: str) -> str:
        value = int(number)
        return f"{value / 10000:g}万"

    def label(key: str) -> str:
        if field.endswith("_hkd"):
            if key.endswith("+"):
                return amount(key[:-1]) + "以上"
            if "-" in key:
                low, high = key.split("-", 1)
                if low == "1":
                    return f"不足{amount(high)}"
                return f"{amount(low)}–{amount(high)}"
            return amount(key)
        return key.replace("-", "–") + ("%" if field.endswith("_pct") else "")

    return [{"value": key, "label": label(key)} for key, _, _ in RANGES[field]]


def midpoint(field: str, band: str, version: str = "advisor_ranges_hk_v1") -> float:
    bands = {"advisor_ranges_hk_v1": RANGES}.get(version)
    if bands is None:
        raise ValueError(f"unsupported range version: {version}")
    for key, low, high in bands[field]:
        if key == band:
            return (low + high) / 2
    if field == "investable_amount_hkd" and band in LEGACY_INVESTABLE_BANDS:
        _, low, high = LEGACY_INVESTABLE_BANDS[band]
        return (low + high) / 2
    raise ValueError(f"invalid range for {field}: {band}")
