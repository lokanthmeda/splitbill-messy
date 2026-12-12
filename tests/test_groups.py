import os

from fastapi.testclient import TestClient

from app.main import create_app


def test_creates_a_group(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    response = client.post(
        "/groups",
        json={"name": "Friday dinner", "participants": ["Dev", "Rhea", "Asha"]},
    )
    assert response.status_code == 201
    assert response.json()["name"] == "Friday dinner"


def test_preserves_apostrophe_and_rejects_blank_name(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "apostrophe.db"))
    client = TestClient(create_app())

    response = client.post(
        "/groups",
        json={"name": "O'Brien dinner", "participants": ["O'Brien"]},
    )
    assert response.status_code == 201
    assert response.json()["participants"] == ["O'Brien"]

    blank = client.post(
        "/groups",
        json={"name": "   ", "participants": ["Asha"]},
    )
    assert blank.status_code in (400, 422)
