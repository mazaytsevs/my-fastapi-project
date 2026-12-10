import sqlite3
from contextlib import asynccontextmanager, closing
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Path as PathParam, status
from pydantic import BaseModel, StringConstraints

DB_PATH = Path(__file__).resolve().parent / "data" / "todo.sqlite3"
ItemId = Annotated[int, PathParam(ge=1, le=2**63 - 1)]


class ItemInput(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    description: str | None = None
    completed: bool = False


class Item(ItemInput):
    id: int


def connect() -> sqlite3.Connection:
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    return db


@asynccontextmanager
async def lifespan(app: FastAPI):
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with closing(connect()) as db, db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT,
                completed INTEGER NOT NULL DEFAULT 0 CHECK (completed IN (0, 1))
            )
        """)
    yield


app = FastAPI(title="ToDo API", lifespan=lifespan)


def item_or_404(row: sqlite3.Row | None) -> Item:
    if row is None:
        raise HTTPException(status_code=404, detail="Item not found")
    return Item.model_validate(dict(row))


@app.post("/items", response_model=Item, status_code=status.HTTP_201_CREATED)
def create_item(item: ItemInput):
    with closing(connect()) as db, db:
        row = db.execute(
            """
            INSERT INTO items (title, description, completed)
            VALUES (:title, :description, :completed)
            RETURNING id, title, description, completed
            """,
            item.model_dump(),
        ).fetchone()
    return item_or_404(row)


@app.get("/items", response_model=list[Item])
def list_items():
    with closing(connect()) as db:
        rows = db.execute(
            "SELECT id, title, description, completed FROM items ORDER BY id"
        ).fetchall()
    return [Item.model_validate(dict(row)) for row in rows]


@app.get("/items/{item_id}", response_model=Item)
def get_item(item_id: ItemId):
    with closing(connect()) as db:
        row = db.execute(
            "SELECT id, title, description, completed FROM items WHERE id = ?",
            (item_id,),
        ).fetchone()
    return item_or_404(row)


@app.put("/items/{item_id}", response_model=Item)
def update_item(item_id: ItemId, item: ItemInput):
    with closing(connect()) as db, db:
        row = db.execute(
            """
            UPDATE items
            SET title = :title, description = :description, completed = :completed
            WHERE id = :id
            RETURNING id, title, description, completed
            """,
            {"id": item_id, **item.model_dump()},
        ).fetchone()
    return item_or_404(row)


@app.delete("/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_item(item_id: ItemId):
    with closing(connect()) as db, db:
        result = db.execute("DELETE FROM items WHERE id = ?", (item_id,))
        if result.rowcount == 0:
            raise HTTPException(status_code=404, detail="Item not found")
