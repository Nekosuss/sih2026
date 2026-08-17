from datetime import date

from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware

from .advisory_pdf import build_advisory_pdf
from .mock_commodities import MOCK_COMMODITIES
from .onion_forecast import get_onion_forecast
from .tur_forecast import get_tur_forecast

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

# Each real model has its own natural horizon unit — onion forecasts 21 days ahead
# (short-term), tur forecasts 6 months ahead (medium-term). Ticker/list calls just need
# *a* valid forecast, so they use these defaults rather than a single hardcoded number.
DEFAULT_HORIZON = {"onion": 21, "tur": 6}


def _forecast_for(key: str, horizon: int | None) -> dict:
    if key == "onion":
        return get_onion_forecast(days=horizon or DEFAULT_HORIZON["onion"])
    if key == "tur":
        return get_tur_forecast(months=horizon or DEFAULT_HORIZON["tur"])
    if key in MOCK_COMMODITIES:
        # Mock data has no real underlying dates — stamp it "as of today" rather than a
        # hardcoded date that would silently go stale. Copy so we don't mutate the shared dict.
        return {**MOCK_COMMODITIES[key], "asOfDate": date.today().isoformat()}
    raise HTTPException(status_code=404, detail=f"Unknown commodity '{key}'")


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/commodities")
def list_commodities():
    out = []
    for key in COMMODITY_ORDER:
        d = _forecast_for(key, None)
        out.append({"key": key, "label": d["label"], "unit": d["unit"]})
    return out


@app.get("/api/commodities/{key}/forecast")
def commodity_forecast(key: str, horizon: int | None = None):
    if key not in COMMODITY_ORDER:
        raise HTTPException(status_code=404, detail=f"Unknown commodity '{key}'")
    return _forecast_for(key, horizon)


@app.get("/api/commodities/{key}/advisory.pdf")
def commodity_advisory_pdf(key: str, horizon: int | None = None):
    if key not in COMMODITY_ORDER:
        raise HTTPException(status_code=404, detail=f"Unknown commodity '{key}'")
    data = _forecast_for(key, horizon)
    pdf_bytes = build_advisory_pdf(data)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{key}-advisory.pdf"'},
    )


@app.get("/api/ticker")
def ticker():
    out = []
    for key in COMMODITY_ORDER:
        d = _forecast_for(key, None)
        last, prev = d["hist"][-1], d["hist"][-2]
        out.append({
            "key": key,
            "label": d["label"],
            "unit": d["unit"],
            "price": last,
            "deltaPct": round(abs((last - prev) / prev) * 100, 1),
            "up": last >= prev,
            "risk": d["risk"],
        })
    return out
