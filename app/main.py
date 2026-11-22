"""TravelerAPI - REST API для колаборативного планування подорожей."""
import logging
import time
from contextlib import asynccontextmanager
from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import UUID

import psycopg
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import repository as repo
from .db import init_schema, pool
from .schemas import LocationCreate, LocationUpdate, TravelPlanCreate, TravelPlanUpdate

log = logging.getLogger("traveler")
STARTED = time.monotonic()


@asynccontextmanager
async def lifespan(_app):
    pool.open(wait=True)
    init_schema()
    yield
    pool.close()


app = FastAPI(title="TravelerAPI", version="1.0.0", lifespan=lifespan)


# --------------------------------------------------------------- serialization

def _json(value):
    if isinstance(value, dict):
        return {k: _json(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json(v) for v in value]
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, UUID):
        return str(value)
    return value


def ok(data, status=200):
    return JSONResponse(_json(data), status_code=status)


def error(status, error_text, **extra):
    body = {"error": error_text, "timestamp": _json(datetime.now(timezone.utc)), **extra}
    return JSONResponse(body, status_code=status)


# ---------------------------------------------------------------- error mapping

@app.exception_handler(RequestValidationError)
async def _validation(_req, exc: RequestValidationError):
    details = []
    for e in exc.errors():
        loc = ".".join(str(p) for p in e.get("loc", ()) if p != "body")
        details.append(f"{loc}: {e.get('msg')}" if loc else e.get("msg"))
    return error(400, "Validation error: " + "; ".join(details), details=details)


@app.exception_handler(StarletteHTTPException)
async def _http(_req, exc: StarletteHTTPException):
    return error(exc.status_code, str(exc.detail))


@app.exception_handler(repo.NotFound)
async def _not_found(_req, exc: repo.NotFound):
    return error(404, str(exc))


@app.exception_handler(repo.VersionConflict)
async def _conflict(_req, exc: repo.VersionConflict):
    return error(
        409,
        "Conflict: resource was modified by another user",
        current_version=exc.current_version,
        message="Reload the resource and retry with the current version",
    )


@app.exception_handler(psycopg.errors.CheckViolation)
@app.exception_handler(psycopg.errors.NotNullViolation)
@app.exception_handler(psycopg.errors.StringDataRightTruncation)
@app.exception_handler(psycopg.errors.NumericValueOutOfRange)
async def _db_validation(_req, exc):
    # Остання лінія захисту - обмеження CHECK у самій БД
    return error(400, f"Validation error: {exc.diag.message_primary}")


@app.exception_handler(psycopg.errors.UniqueViolation)
async def _unique(_req, exc):
    return error(409, "Conflict: concurrent modification, please retry")


@app.exception_handler(Exception)
async def _internal(_req, exc):
    log.exception("Unhandled error")
    return error(500, "Internal server error")


# -------------------------------------------------------------------- routes

def _uuid(value: str) -> UUID:
    try:
        return UUID(value)
    except ValueError:
        # некоректний id не може існувати в БД
        raise repo.NotFound("Resource not found")


@app.get("/health")
def health():
    t0 = time.perf_counter()
    try:
        repo.ping()
        db_status, status, code = "healthy", "healthy", 200
    except Exception:
        db_status, status, code = "unhealthy", "unhealthy", 503
    return ok({
        "status": status,
        "timestamp": datetime.now(timezone.utc),
        "uptime": round((time.monotonic() - STARTED) * 1000),
        "database": {"status": db_status,
                     "responseTime": round((time.perf_counter() - t0) * 1000, 2)},
    }, code)


@app.get("/api/travel-plans")
def list_travel_plans():
    return ok(repo.list_plans())


@app.post("/api/travel-plans")
def create_travel_plan(body: TravelPlanCreate):
    return ok(repo.create_plan(body.model_dump(exclude_unset=True)), 201)


@app.get("/api/travel-plans/{plan_id}")
def get_travel_plan(plan_id: str):
    return ok(repo.get_plan(_uuid(plan_id)))


@app.put("/api/travel-plans/{plan_id}")
def update_travel_plan(plan_id: str, body: TravelPlanUpdate):
    data = body.model_dump(exclude_unset=True)
    version = data.pop("version")
    return ok(repo.update_plan(_uuid(plan_id), data, version))


@app.delete("/api/travel-plans/{plan_id}")
def delete_travel_plan(plan_id: str):
    repo.delete_plan(_uuid(plan_id))
    return Response(status_code=204)


@app.post("/api/travel-plans/{plan_id}/locations")
def add_location(plan_id: str, body: LocationCreate):
    return ok(repo.add_location(_uuid(plan_id), body.model_dump(exclude_unset=True)), 201)


@app.put("/api/locations/{location_id}")
def update_location(location_id: str, body: LocationUpdate):
    data = body.model_dump(exclude_unset=True)
    version = data.pop("version")
    return ok(repo.update_location(_uuid(location_id), data, version))


@app.delete("/api/locations/{location_id}")
def delete_location(location_id: str):
    repo.delete_location(_uuid(location_id))
    return Response(status_code=204)
