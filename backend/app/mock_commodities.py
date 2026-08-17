"""
Potato and gram don't have trained models yet (see CLAUDE.md — onion and tur are the
real ones so far). Same demo figures the frontend used to hardcode in
src/data/commodities.ts, just moved server-side so the API is the single
source of truth instead of the mock data living in the client bundle.
"""

MOCK_COMMODITIES = {
    "potato": {
        "key": "potato",
        "label": "Potato",
        "unit": "₹/kg",
        "model": "Prophet + cold-storage release rate",
        "hist": [19, 18, 18, 19, 20, 19, 21, 20, 22, 21, 23, 22],
        "forecast": [22, 22.5, 23, 22.8, 23.5, 24, 23.8],
        "band": 2.2,
        "spikePct": 3.4,
        "risk": 22,
        "riskLabel": "Low risk",
        "alertHeadline": "Forecast shows <strong>+3.4%</strong> drift over 3 weeks",
        "alertBody": (
            "Cold-storage release pace is steady. Movement is within normal seasonal variance — "
            "no intervention signal at this time."
        ),
        "memoBody": (
            "No buffer action required. Continue routine monitoring of cold-storage release rates "
            "in UP and West Bengal."
        ),
        "memoQty": "—",
        "memoWindow": "Routine",
        "factors": [
            {"name": "Cold storage release", "desc": "UP + WB release pace", "val": 24, "dir": "pos"},
            {"name": "Market arrivals", "desc": "Consistent with average", "val": 10, "dir": "neg"},
            {"name": "Transport cost index", "desc": "Diesel-linked freight proxy", "val": 8, "dir": "pos"},
            {"name": "Seasonal demand", "desc": "Typical for the period", "val": 12, "dir": "pos"},
        ],
    },
    "gram": {
        "key": "gram",
        "label": "Gram (Chana)",
        "unit": "₹/kg",
        "model": "XGBoost + production estimates",
        "hist": [68, 69, 70, 69, 71, 72, 71, 73, 74, 73, 75, 76],
        "forecast": [76, 77, 78, 79, 80, 81, 82],
        "band": 3,
        "spikePct": 8.3,
        "risk": 47,
        "riskLabel": "Moderate",
        "alertHeadline": "Forecast shows <strong>+8.3%</strong> rise over 3 weeks",
        "alertBody": (
            "Production estimates were revised down slightly this cycle; combined with steady "
            "demand this pushes the forecast band upward."
        ),
        "memoBody": (
            "Prepare 900T for phased release if prices sustain above the moderate-risk band for "
            "two consecutive weeks."
        ),
        "memoQty": "900 T",
        "memoWindow": "Days 12–18",
        "factors": [
            {"name": "Production estimate", "desc": "Revised down this cycle", "val": 26, "dir": "pos"},
            {"name": "Market arrivals", "desc": "Slightly below average", "val": 18, "dir": "pos"},
            {"name": "Demand (dal mills)", "desc": "Steady processing demand", "val": 14, "dir": "pos"},
            {"name": "Buffer stock levels", "desc": "Current reserve adequacy", "val": 10, "dir": "neg"},
        ],
    },
}
