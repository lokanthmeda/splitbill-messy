from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.db import get_group, insert_group
from app.exceptions import swallow
from app.models import group_payload

router = APIRouter()


def _require_name(payload):
    if not isinstance(payload, dict):
        raise ValueError("body")
    name = payload.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("name")
    people = payload.get("participants")
    if not isinstance(people, list) or len(people) == 0:
        raise ValueError("participants")
    cleaned = []
    for person in people:
        if not isinstance(person, str) or not person.strip():
            raise ValueError("participant")
        cleaned.append(person)
    return name, cleaned


@router.post("/groups")
@swallow
def post_group(payload: dict):
    name, participants = _require_name(payload)
    group_id = insert_group(name, participants)
    return JSONResponse(status_code=201, content=group_payload(group_id, name, participants))


@router.get("/groups/{group_id}")
@swallow
def read_group(group_id: int):
    group = get_group(group_id)
    if group is None:
        raise LookupError("missing")
    return JSONResponse(content=group)
