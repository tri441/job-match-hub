from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .api import admin, auth, employer, feedback, jobs, profile
from .core import load_ocr_config, load_weights, settings
from .seed import seed


@asynccontextmanager
async def lifespan(_: FastAPI):
    load_weights()
    load_ocr_config()
    seed()
    yield


app = FastAPI(lifespan=lifespan)


@app.middleware("http")
async def check_origin(request: Request, call_next):
    if request.method not in ("GET", "HEAD", "OPTIONS") and request.headers.get("origin") != settings.frontend_url:
        return JSONResponse({"detail": "bad_origin"}, 403)
    return await call_next(request)


app.add_middleware(CORSMiddleware, allow_origins=[settings.frontend_url], allow_credentials=True,
                   allow_methods=["GET", "POST", "PUT", "DELETE"], allow_headers=["Content-Type"])

app.include_router(auth.router)
app.include_router(profile.router)
app.include_router(jobs.router)
app.include_router(employer.router)
app.include_router(admin.router)
app.include_router(feedback.router)
