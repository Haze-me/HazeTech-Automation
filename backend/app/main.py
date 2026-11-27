from fastapi import APIRouter, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from .config import get_settings
from .deps import DB
from .routers import auth, conversations, followups, leads, outreach, reports, settings
from .services.leads import DuplicateLead

config = get_settings()
app = FastAPI(title="HazeTech Automation API", version="0.1.0", redoc_url=None)

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


@app.middleware("http")
async def protect_and_harden(request: Request, call_next):
    # Cross-site request forgery protection: a browser always names the page making a change.
    if request.method not in SAFE_METHODS:
        origin = request.headers.get("origin")
        own = f"{request.url.scheme}://{request.url.netloc}"  # lets /docs work
        if origin:
            if origin not in config.origins and origin != own:
                return JSONResponse({"detail": "Request origin is not allowed"}, 403)
        elif request.headers.get("sec-fetch-site") == "cross-site":
            return JSONResponse({"detail": "Request origin is not allowed"}, 403)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    if config.is_production:
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    return response


# Added last so it is outermost and also labels error responses.
app.add_middleware(
    CORSMiddleware, allow_origins=config.origins, allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"], allow_headers=["Content-Type"],
    expose_headers=["Content-Disposition", "Retry-After"],
)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, error: RequestValidationError):
    errors = [{"field": str(e["loc"][-1]), "message": e["msg"].removeprefix("Value error, ")}
              for e in error.errors()]
    summary = "; ".join(f"{e['field'].replace('_', ' ')}: {e['message']}" for e in errors[:3])
    return JSONResponse({"detail": summary, "errors": errors}, 422)


@app.exception_handler(DuplicateLead)
async def duplicate_lead(request: Request, error: DuplicateLead):
    detail = ("A lead with these details already exists" if error.blocking
              else "This may be a duplicate of an existing lead")
    code = "duplicate" if error.blocking else "possible_duplicate"
    return JSONResponse({"detail": detail, "code": code, "matches": error.matches}, 409)


@app.exception_handler(IntegrityError)
async def integrity_error(request: Request, error: IntegrityError):
    return JSONResponse({"detail": "This conflicts with an existing record"}, 409)


api = APIRouter(prefix="/api/v1")
for module in (auth, leads, outreach, followups, conversations, reports, settings):
    api.include_router(module.router)
app.include_router(api)


@app.get("/health", tags=["Health"])
def health(db: DB):
    db.execute(text("SELECT 1"))
    return {"status": "ok"}
