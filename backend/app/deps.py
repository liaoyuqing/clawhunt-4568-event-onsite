from typing import Annotated

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from .db import get_db
from .ports import resolve_actor


def get_actor(x_actor_id: Annotated[str | None, Header()] = None) -> str:
    return resolve_actor(x_actor_id)


DbSession = Annotated[Session, Depends(get_db)]
Actor = Annotated[str, Depends(get_actor)]


def not_found(code: str, message: str) -> HTTPException:
    return HTTPException(status_code=404, detail={"code": code, "message": message})


def bad_request(code: str, message: str, **extra) -> HTTPException:
    payload = {"code": code, "message": message}
    payload.update(extra)
    return HTTPException(status_code=422, detail=payload)


def conflict(code: str, message: str, **extra) -> HTTPException:
    payload = {"code": code, "message": message}
    payload.update(extra)
    return HTTPException(status_code=409, detail=payload)
