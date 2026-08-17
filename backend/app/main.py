from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from .mock_commodities import MOCK_COMMODITIES
from .onion_forecast import get_onion_forecast

app = FastAPI(title="Mandi Pulse API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5183",
        "http://127.0.0.1:5183",
    ],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

COMMODITY_ORDER = ["onion", "tur", "potato", "gram"]


def _forecast_for(key: str, days: int) -> dict:
    if key == "onion":
        return get_onion_forecast(days=days)
    if key in MOCK_COMMODITIES:
        return MOCK_COMMODITIES[key]
    raise HTTPException(status_code=404, detail=f"Unknown commodity '{key}'")


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/commodities")
def list_commodities():
    out = []
    for key in COMMODITY_ORDER:
        d = _forecast_for(key, 21)
        out.append({"key": key, "label": d["label"], "unit": d["unit"]})
    return out


@app.get("/api/commodities/{key}/forecast")
def commodity_forecast(key: str, days: int = 21):
    if key not in COMMODITY_ORDER:
        raise HTTPException(status_code=404, detail=f"Unknown commodity '{key}'")
    return _forecast_for(key, days)


@app.get("/api/ticker")
def ticker():
    out = []
    for key in COMMODITY_ORDER:
        d = _forecast_for(key, 21)
        last, prev = d["hist"][-1], d["hist"][-2]
        out.append({
            "key": key,
            "label": d["label"],
            "unit": d["unit"],
            "price": last,
            "deltaPct": round(abs((last - prev) / prev) * 100, 1),
            "up": last >= prev,
        })
    return out
