import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import api_router
from app.core.config import settings
from app.core.errors import WeatherGPTError
from app.location.pincode_service import pincode_service
from app.db.base import init_db

logging.basicConfig(level=logging.DEBUG if settings.DEBUG else logging.INFO,
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("weathergpt")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("WeatherGPT starting (env=%s)", settings.APP_ENV)
    pincode_service.load_data()
    init_db()
    yield
    logger.info("WeatherGPT shutdown")


app = FastAPI(
    title="WeatherGPT API",
    description="Conversational weather intelligence for India (Open-Meteo data; official alerts only when a verified source is configured).",
    version="2.0.0",
    lifespan=lifespan,
)

_wildcard = "*" in settings.CORS_ORIGINS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=not _wildcard,  # browsers reject "*" together with credentials
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(WeatherGPTError)
async def weathergpt_error_handler(request: Request, exc: WeatherGPTError):
    return JSONResponse(status_code=exc.status_code, content={"error": exc.code, "detail": exc.message})


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s", request.url.path)
    return JSONResponse(status_code=500, content={"error": "internal_error", "detail": "Unexpected server error."})


app.include_router(api_router)


@app.get("/", tags=["Health"])
async def root():
    return {"status": "online", "service": "WeatherGPT API", "version": app.version, "docs": "/docs"}


@app.get("/health", tags=["Health"])
async def health():
    return {"status": "ok", "pincode_index_loaded": pincode_service.loaded, "pincodes": len(pincode_service.offices)}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host=settings.HOST, port=settings.PORT, reload=settings.DEBUG)
