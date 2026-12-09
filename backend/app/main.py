from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import APIRouter, FastAPI, HTTPException, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import BASE_DIR, settings
from .database import Base, SessionLocal, engine
from .routers import admin, auth, cases, consultations
from .seed import seed_initial_data


FRONTEND_DIST_DIR: Path = BASE_DIR.parent / "frontend" / "dist"
BACKEND_ASSETS_DIR: Path = Path(__file__).resolve().parent / "assets"

FAVICON_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
    '<rect width="64" height="64" rx="14" fill="#060E1C"/>'
    '<polygon points="32,6 44,18 58,18 58,32 46,44 32,58 18,44 6,32 6,18 20,18" '
    'fill="#0E8C9B" stroke="#C9A227" stroke-width="3"/>'
    '<circle cx="32" cy="32" r="9" fill="#C9A227"/>'
    "</svg>"
)

BRAND_STATIC_FILES: dict[str, tuple[str, str]] = {
    "/zagrous-logo.jpg": ("zagrous-logo.jpg", "image/jpeg"),
    "/zagrous-emblem.png": ("zagrous-emblem.png", "image/png"),
    "/zagrous-lockup.png": ("zagrous-lockup.png", "image/png"),
}

SPA_ROUTE_PREFIXES = (
    "/login",
    "/account",
    "/cases",
    "/consultations",
    "/admin/rules",
    "/admin/subscriptions",
)

STATIC_OR_BINARY_SUFFIXES = (
    ".pdf",
    ".png",
    ".jpg",
    ".jpeg",
    ".svg",
    ".ico",
    ".js",
    ".css",
    ".map",
    ".woff",
    ".woff2",
    ".ttf",
    ".json",
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_initial_data(db)
    yield


app = FastAPI(
    title="ZAGROUS — Smart Trade Folder API",
    description="ZAGROUS BARAZESH AI-Powered Global Trade Solutions — Intelligent Trade Case Verification & Risk Engine",
    version="1.0.0",
    lifespan=lifespan,
)

origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_origin_regex=r"https?://.*",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)


def _serve_file_get_or_head(file_path: Path, media_type: str, method: str, cache_control: str = "public, max-age=3600") -> Response:
    headers = {
        "Cache-Control": cache_control,
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "strict-origin-when-cross-origin",
    }
    if method.upper() == "HEAD":
        headers["Content-Length"] = str(file_path.stat().st_size)
        return Response(content=b"", status_code=200, media_type=media_type, headers=headers)
    return FileResponse(file_path, media_type=media_type, headers=headers)


def _serve_spa_index(method: str) -> Response:
    index_file = FRONTEND_DIST_DIR / "index.html"
    if index_file.exists():
        return _serve_file_get_or_head(index_file, "text/html; charset=utf-8", method, cache_control="no-cache")
    headers = {
        "Cache-Control": "no-cache",
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "strict-origin-when-cross-origin",
    }
    fallback_html = "<!doctype html><html><body>ZAGROUS Smart Trade Folder API is running.</body></html>"
    if method.upper() == "HEAD":
        return Response(content=b"", status_code=200, media_type="text/html; charset=utf-8", headers=headers)
    return HTMLResponse(content=fallback_html, status_code=200, headers=headers)


def _is_direct_api_call(request: Request, path: str) -> bool:
    if (
        path == "/api"
        or path.startswith("/api/")
        or path.startswith("/assets/")
        or path.startswith("/docs")
        or path.startswith("/redoc")
        or path in ("/openapi.json", "/health", "/me", "/rules", "/admin/audit-logs", "/favicon.ico")
        or path in BRAND_STATIC_FILES
        or path.startswith("/documents/")
        or path.startswith("/cases/sample-files")
        or path.endswith(STATIC_OR_BINARY_SUFFIXES)
    ):
        return True

    accept = (request.headers.get("accept") or "").lower()
    has_api_auth = bool(
        request.headers.get("x-arena-token")
        or request.headers.get("authorization")
        or request.query_params.get("access_token")
    )
    if path != "/" and has_api_auth and "text/html" not in accept:
        return True
    if path != "/" and "application/json" in accept and "text/html" not in accept:
        return True
    return False


@app.middleware("http")
async def spa_and_security_headers_middleware(request: Request, call_next):
    path = request.url.path

    if request.method in ("GET", "HEAD"):
        # Serve ZAGROUS brand logo files from dist/ or backend/app/assets/
        if path in BRAND_STATIC_FILES:
            fname, mtype = BRAND_STATIC_FILES[path]
            for candidate in (FRONTEND_DIST_DIR / fname, BACKEND_ASSETS_DIR / fname):
                if candidate.is_file():
                    return _serve_file_get_or_head(candidate, mtype, request.method)

        index_file = FRONTEND_DIST_DIR / "index.html"
        if index_file.exists() and not _is_direct_api_call(request, path):
            accept = (request.headers.get("accept") or "").lower()
            is_spa_navigation = (
                path == "/"
                or path.startswith(SPA_ROUTE_PREFIXES)
                or "text/html" in accept
            )
            if is_spa_navigation:
                return _serve_spa_index(request.method)

    resp = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return resp


@app.exception_handler(RequestValidationError)
async def bilingual_validation_exception_handler(_request: Request, exc: RequestValidationError):
    for err in exc.errors():
        msg = str(err.get("msg", ""))
        if "BILINGUAL::" in msg:
            parts = msg.split("BILINGUAL::", 1)[1].split("::")
            if len(parts) >= 3:
                return JSONResponse(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    content={
                        "detail": {
                            "field": parts[0],
                            "message_fa": parts[1],
                            "message_en": parts[2],
                        }
                    },
                )
    first = exc.errors()[0] if exc.errors() else {}
    loc = ".".join(str(x) for x in first.get("loc", []) if x != "body")
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "detail": {
                "field": loc or "form",
                "message_fa": f"مقدار واردشده در فیلد «{loc or 'فرم'}» معتبر نیست.",
                "message_en": first.get("msg", "Invalid input payload."),
            }
        },
    )


@app.api_route("/", methods=["GET", "HEAD"], include_in_schema=False)
def root_spa(request: Request) -> Response:
    return _serve_spa_index(request.method)


@app.api_route("/favicon.ico", methods=["GET", "HEAD"], include_in_schema=False)
def favicon(request: Request) -> Response:
    emblem = BACKEND_ASSETS_DIR / "zagrous-emblem.png"
    if emblem.is_file():
        return _serve_file_get_or_head(emblem, "image/png", request.method)
    if request.method.upper() == "HEAD":
        return Response(content=b"", status_code=200, media_type="image/svg+xml")
    return Response(content=FAVICON_SVG, status_code=200, media_type="image/svg+xml")


api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(consultations.router)
api_router.include_router(cases.router)
api_router.include_router(admin.router)


@api_router.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "healthy", "service": "zagrous-smart-trade-folder"}


# Mount compiled frontend assets if present at startup, plus dynamic fallback route
if (FRONTEND_DIST_DIR / "assets").exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST_DIR / "assets")), name="frontend-assets")
else:
    @app.api_route("/assets/{asset_path:path}", methods=["GET", "HEAD"], include_in_schema=False)
    def dynamic_assets(asset_path: str) -> Response:
        assets_root = (FRONTEND_DIST_DIR / "assets").resolve()
        target = (assets_root / asset_path).resolve()
        if not str(target).startswith(str(assets_root)) or not target.is_file():
            raise HTTPException(status_code=404, detail="Asset not found")
        return FileResponse(target)


# Mount API at `/api` and direct root paths
app.include_router(api_router, prefix="/api")
app.include_router(api_router)
