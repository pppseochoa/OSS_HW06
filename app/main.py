import sqlite3
from datetime import datetime, timezone
from os import getenv
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from app.domain.patterns import SEOUL_TIME, load_patterns, select_region_candidates, time_band_for
from app.history import RecommendationHistory
from app.llm import LLMClient
from app.metrics import LLMMetrics
from app.service import recommend_candidates


APP_DIR = Path(__file__).resolve().parent
LLM_SETTINGS = ("FACTCHAT_API_KEY", "FACTCHAT_API_URL", "FACTCHAT_MODEL")
DB_ERRORS = (OSError, sqlite3.Error)


class RecommendationRequest(BaseModel):
    current_location: str
    max_distance_km: float = Field(ge=0, strict=True, allow_inf_nan=False)


def create_app(*, db_path=None, now=None, llm_post=None):
    app = FastAPI(title="Taxi Demand Advisor")
    app.mount("/static", StaticFiles(directory=APP_DIR / "static"), name="static")
    templates = Jinja2Templates(directory=APP_DIR / "templates")
    history = RecommendationHistory(Path(db_path or getenv("TAXI_DB_PATH", "data/taxi.sqlite3")))
    data, regions = load_patterns()
    clock = now or (lambda: datetime.now(timezone.utc))

    @app.exception_handler(RequestValidationError)
    async def handle_invalid_request(request: Request, error: RequestValidationError):
        return JSONResponse(
            status_code=422, content={"detail": "현재 위치와 이동 반경(0 이상의 숫자)을 확인하세요."}
        )

    @app.get("/", response_class=HTMLResponse)
    def index(request: Request):
        return templates.TemplateResponse(
            request=request, name="index.html", context={"regions": regions.values()}
        )

    @app.post("/api/recommend")
    def recommend(body: RecommendationRequest):
        requested_at = clock().astimezone(SEOUL_TIME)
        time_band = time_band_for(requested_at, data["time_bands"])
        try:
            candidates = select_region_candidates(
                regions, body.current_location, body.max_distance_km, time_band
            )
        except ValueError as error:
            raise HTTPException(status_code=422, detail="등록된 현재 위치를 선택하세요.") from error

        try:
            history.check_writable()
        except DB_ERRORS as error:
            raise HTTPException(status_code=503, detail="추천 이력을 저장할 수 없습니다.") from error

        origin = regions[body.current_location]
        metrics = LLMMetrics()
        client = LLMClient(
            current_location={"region": origin["region_id"], "name": origin["name"]},
            time_band=time_band,
            post=llm_post,
            has_api_key=True if llm_post is not None else None,
            metrics=metrics,
        )
        recommendations = recommend_candidates(candidates, recommend=client.recommend, metrics=metrics)
        by_region = {candidate["region_id"]: candidate for candidate in candidates}
        source = "no_candidates"
        if recommendations:
            source = "fallback" if metrics.fallback_count else "llm"
        result = {
            "requested_at": requested_at.isoformat(timespec="seconds"),
            "current_location": origin["region_id"],
            "current_location_name": origin["name"],
            "max_distance_km": body.max_distance_km,
            "time_band": time_band,
            "data_source": data["data_source"]["type"],
            "dataset_version": data["dataset_version"],
            "source": source,
            "recommendations": [
                {
                    **item,
                    "rank": rank,
                    "name": by_region[item["region"]]["name"],
                    "distance_km": round(by_region[item["region"]]["distance_km"], 2),
                    "reference_score": by_region[item["region"]]["reference_score"],
                }
                for rank, item in enumerate(recommendations, start=1)
            ],
        }
        try:
            request_id = history.save(result, metrics)
        except DB_ERRORS as error:
            raise HTTPException(status_code=503, detail="추천 이력을 저장할 수 없습니다.") from error
        return {"request_id": request_id, **result}

    @app.get("/api/history")
    def get_history(limit: int = Query(default=20, ge=1, le=100)):
        try:
            return {"history": history.recent(limit)}
        except DB_ERRORS as error:
            raise HTTPException(status_code=503, detail="추천 이력을 불러올 수 없습니다.") from error

    @app.get("/api/stats")
    def get_stats():
        try:
            return history.stats()
        except DB_ERRORS as error:
            raise HTTPException(status_code=503, detail="운영 지표를 불러올 수 없습니다.") from error

    @app.get("/health")
    def health():
        result = {
            "status": "ok",
            "database": "ok",
            "llm_configured": all(getenv(name, "").strip() for name in LLM_SETTINGS),
            "version": getenv("APP_VERSION") or getenv("GIT_COMMIT_SHA") or "0.1.0",
        }
        try:
            history.check()
        except DB_ERRORS:
            result.update(status="unavailable", database="unavailable")
            return JSONResponse(status_code=503, content=result)
        return result

    return app


app = create_app()
