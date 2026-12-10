import secrets
import sqlite3
from contextlib import asynccontextmanager, closing
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, HttpUrl

DB_PATH = Path(__file__).resolve().parent / "data" / "links.sqlite3"


class LinkInput(BaseModel):
    url: HttpUrl


class LinkInfo(BaseModel):
    short_id: str
    full_url: str


class ShortLink(LinkInfo):
    short_url: str


@asynccontextmanager
async def lifespan(app: FastAPI):
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(DB_PATH)) as db, db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS links (
                short_id TEXT PRIMARY KEY,
                full_url TEXT NOT NULL
            )
        """)
    yield


app = FastAPI(title="Short URL API", lifespan=lifespan)


def get_full_url(short_id: str) -> str:
    with closing(sqlite3.connect(DB_PATH)) as db:
        row = db.execute(
            "SELECT full_url FROM links WHERE short_id = ?", (short_id,)
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Short URL not found")
    return row[0]


@app.post("/shorten", response_model=ShortLink, status_code=status.HTTP_201_CREATED)
def shorten(link: LinkInput, request: Request):
    full_url = str(link.url)
    with closing(sqlite3.connect(DB_PATH)) as db, db:
        for _ in range(10):
            short_id = secrets.token_hex(4)
            result = db.execute(
                """
                INSERT INTO links (short_id, full_url) VALUES (?, ?)
                ON CONFLICT(short_id) DO NOTHING
                """,
                (short_id, full_url),
            )
            if result.rowcount:
                break
        else:
            raise HTTPException(status_code=503, detail="Could not allocate a short ID")

    return ShortLink(
        short_id=short_id,
        full_url=full_url,
        short_url=str(request.url_for("follow_short_link", short_id=short_id)),
    )


@app.get("/stats/{short_id}", response_model=LinkInfo)
def link_stats(short_id: str):
    return LinkInfo(short_id=short_id, full_url=get_full_url(short_id))


@app.get(
    "/{short_id}",
    response_class=RedirectResponse,
    status_code=status.HTTP_307_TEMPORARY_REDIRECT,
)
def follow_short_link(short_id: str):
    return RedirectResponse(get_full_url(short_id))
