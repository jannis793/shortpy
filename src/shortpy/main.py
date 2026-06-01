from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Form, HTTPException, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address
from sqlalchemy.orm import Session

from shortpy.config import Settings, get_settings
from shortpy.database import engine, get_db
from shortpy.models import Base, Link
from shortpy.schemas import ClickRead, LinkCreate, LinkRead, LinkStats
from shortpy.services import (
    ClickContext,
    LinkNotFoundError,
    ShortCodeTakenError,
    create_link,
    get_stats,
    record_click,
)

PACKAGE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(PACKAGE_DIR / "templates"))
limiter = Limiter(key_func=get_remote_address)

def rate_limit_handler(request: Request, exc: RateLimitExceeded) -> HTMLResponse:
    return HTMLResponse("Rate limit exceeded", status_code=429)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="shortpy",
    summary="Self-hosted URL shortener with redirects, analytics, and a simple web UI.",
    version="0.1.0",
    lifespan=lifespan,
)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, rate_limit_handler)
app.add_middleware(SlowAPIMiddleware)
app.mount("/static", StaticFiles(directory=str(PACKAGE_DIR / "static")), name="static")


def short_url(settings: Settings, code: str) -> str:
    return f"{str(settings.base_url).rstrip('/')}/{code}"


def serialize_link(link: Link, settings: Settings) -> LinkRead:
    return LinkRead(
        code=link.code,
        target_url=link.target_url,
        short_url=short_url(settings, link.code),
        clicks=link.clicks,
        created_at=link.created_at,
    )


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def home(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "index.html",
        {"request": request, "created": None, "error": None},
    )


@app.post("/", response_class=HTMLResponse, include_in_schema=False)
@limiter.limit(lambda: get_settings().rate_limit)
def create_from_form(
    request: Request,
    target_url: str = Form(...),
    custom_code: str | None = Form(default=None),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> HTMLResponse:
    try:
        payload = LinkCreate(target_url=target_url, custom_code=custom_code or None)
        link = create_link(db, str(payload.target_url), settings.code_length, payload.custom_code)
    except (ValueError, ShortCodeTakenError) as exc:
        return templates.TemplateResponse(
            request,
            "index.html",
            {"request": request, "created": None, "error": str(exc)},
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    return templates.TemplateResponse(
        request,
        "index.html",
        {"request": request, "created": serialize_link(link, settings), "error": None},
        status_code=status.HTTP_201_CREATED,
    )


@app.post("/api/links", response_model=LinkRead, status_code=status.HTTP_201_CREATED)
@limiter.limit(lambda: get_settings().rate_limit)
def create_short_link(
    request: Request,
    payload: LinkCreate,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> LinkRead:
    try:
        link = create_link(db, str(payload.target_url), settings.code_length, payload.custom_code)
    except ShortCodeTakenError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return serialize_link(link, settings)


@app.get("/api/links/{code}", response_model=LinkStats)
def read_link_stats(
    code: str,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> LinkStats:
    try:
        link, recent = get_stats(db, code)
    except LinkNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Short link not found.",
        ) from exc
    data = serialize_link(link, settings).model_dump()
    data["recent_clicks"] = [
        ClickRead(
            created_at=click.created_at,
            ip_address=click.ip_address,
            user_agent=click.user_agent,
            referer=click.referer,
        )
        for click in recent
    ]
    return LinkStats(**data)


@app.get("/{code}", include_in_schema=False)
def redirect_to_target(
    code: str,
    request: Request,
    db: Session = Depends(get_db),
) -> RedirectResponse:
    try:
        link = record_click(
            db,
            code,
            ClickContext(
                ip_address=get_remote_address(request),
                user_agent=request.headers.get("user-agent"),
                referer=request.headers.get("referer"),
            ),
        )
    except LinkNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Short link not found.",
        ) from exc
    return RedirectResponse(link.target_url, status_code=status.HTTP_301_MOVED_PERMANENTLY)
