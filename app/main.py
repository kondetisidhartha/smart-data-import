"""Connects the parts of the app."""

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .errors import AppError
from .router import router

STATIC = Path(__file__).parent / "static"

app = FastAPI(title="Smart Data Import")
app.include_router(router)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/", include_in_schema=False)
async def show_page() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.exception_handler(AppError)
async def show_problem(_: Request, problem: AppError) -> JSONResponse:
    return JSONResponse({"detail": str(problem)}, problem.status)


@app.middleware("http")
async def add_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path == "/":
        # Only files of this site may run, so text from a table can never become code.
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
        )
    return response
