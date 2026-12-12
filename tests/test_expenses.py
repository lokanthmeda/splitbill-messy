import os

from fastapi.testclient import TestClient

from app.main import create_app


def test_stores_an_expense(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    created = client.post("/groups", json={"name": "Trip", "participants": ["Asha", "Dev"]})
    group_id = created.json()["id"]
    response = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "50.00", "description": "cab"},
    )
    assert response.status_code == 201
    assert response.json()["payer"] == "Asha"


def test_whole_rupee_split_and_leftover_order(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "settlement.db"))
    client = TestClient(create_app())
    created = client.post(
        "/groups",
        json={"name": "Trip", "participants": ["Dev", "Rhea", "Asha"]},
    )
    group_id = created.json()["id"]
    response = client.post(
        f"/groups/{group_id}/expenses",
        json={
            "payer": "Asha",
            "amount": "100.00",
            "description": "dinner",
            "participants": ["Dev", "Rhea", "Asha"],
        },
    )
    assert response.status_code == 201

    settlement = client.get(f"/groups/{group_id}/settlement")
    assert settlement.status_code == 200
    assert settlement.json()["transfers"] == [
        {"from": "Dev", "to": "Asha", "amount": "34.00"},
        {"from": "Rhea", "to": "Asha", "amount": "33.00"},
    ]


def test_omitted_participants_uses_group_order(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "default.db"))
    client = TestClient(create_app())
    created = client.post(
        "/groups",
        json={"name": "Trip", "participants": ["Asha", "Dev"]},
    )
    group_id = created.json()["id"]
    response = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "50.00", "description": "cab"},
    )
    assert response.status_code == 201
    assert response.json()["participants"] == ["Asha", "Dev"]


def test_invalid_expenses_and_missing_group_do_not_crash(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "errors.db"))
    client = TestClient(create_app())
    created = client.post(
        "/groups",
        json={"name": "Trip", "participants": ["Asha", "Dev"]},
    )
    group_id = created.json()["id"]

    bad_amount = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "not-money", "description": "cab"},
    )
    assert bad_amount.status_code in (400, 422)
    assert bad_amount.status_code != 500

    unknown_payer = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Rhea", "amount": "50.00", "description": "cab"},
    )
    assert unknown_payer.status_code in (400, 422)
    assert unknown_payer.status_code != 500

    missing = client.get("/groups/99999/settlement")
    assert missing.status_code == 404
