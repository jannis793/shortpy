import secrets
import string
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from shortpy.models import Click, Link

ALPHABET = string.ascii_letters + string.digits
RESERVED_CODES = {
    "api",
    "docs",
    "openapi.json",
    "redoc",
    "static",
}


class ShortCodeTakenError(ValueError):
    pass


class LinkNotFoundError(LookupError):
    pass


@dataclass(frozen=True)
class ClickContext:
    ip_address: str | None = None
    user_agent: str | None = None
    referer: str | None = None


def generate_code(length: int = 7) -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(length))


def create_link(
    db: Session,
    target_url: str,
    code_length: int,
    custom_code: str | None = None,
) -> Link:
    if custom_code:
        if custom_code.lower() in RESERVED_CODES:
            raise ShortCodeTakenError(f"Short code '{custom_code}' is reserved.")
        if get_link(db, custom_code) is not None:
            raise ShortCodeTakenError(f"Short code '{custom_code}' is already in use.")
        code = custom_code
    else:
        code = _unique_code(db, code_length)

    link = Link(code=code, target_url=target_url)
    db.add(link)
    db.commit()
    db.refresh(link)
    return link


def get_link(db: Session, code: str) -> Link | None:
    return db.scalar(select(Link).where(Link.code == code))


def get_stats(db: Session, code: str) -> tuple[Link, list[Click]]:
    link = get_link(db, code)
    if link is None:
        raise LinkNotFoundError(code)
    recent = list(
        db.scalars(
            select(Click)
            .where(Click.link_id == link.id)
            .order_by(Click.created_at.desc())
            .limit(25)
        )
    )
    return link, recent


def record_click(db: Session, code: str, context: ClickContext) -> Link:
    link = get_link(db, code)
    if link is None:
        raise LinkNotFoundError(code)

    link.clicks += 1
    db.add(
        Click(
            link=link,
            ip_address=context.ip_address,
            user_agent=context.user_agent,
            referer=context.referer,
        )
    )
    db.commit()
    db.refresh(link)
    return link


def _unique_code(db: Session, length: int) -> str:
    for _ in range(10):
        code = generate_code(length)
        if get_link(db, code) is None:
            return code
    raise RuntimeError("Could not generate a unique short code.")
