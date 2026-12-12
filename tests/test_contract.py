import os

from fastapi.testclient import TestClient

from app.config import currency_label, database_path
from app.currency_utils import (
    as_money,
    cents_to_money,
    money_to_cents,
    parse_money,
    round_rupees,
    to_float,
)
from app.db import get_group, insert_expense, insert_group, list_expenses
from app.exceptions import swallow
from app.main import create_app
from app.models import expense_payload, group_payload, transfer_payload
from app.notifications import format_summary
from app.settlement_engine import balances_for, settle


def make_client(tmp_path, monkeypatch):
    db_path = os.path.join(tmp_path, "contract.db")
    monkeypatch.setenv("SPLITBILL_DB", db_path)
    return TestClient(create_app()), db_path


def test_payer_first_keeps_leftover(tmp_path, monkeypatch):
    client, _ = make_client(tmp_path, monkeypatch)
    created = client.post(
        "/groups",
        json={"name": "Dinner", "participants": ["Asha", "Dev", "Rhea"]},
    )
    group_id = created.json()["id"]
    client.post(
        f"/groups/{group_id}/expenses",
        json={
            "payer": "Asha",
            "amount": "100.00",
            "description": "Dinner",
        },
    )

    response = client.get(f"/groups/{group_id}/settlement")

    assert response.status_code == 200
    assert response.json()["transfers"] == [
        {"from": "Dev", "to": "Asha", "amount": "33.00"},
        {"from": "Rhea", "to": "Asha", "amount": "33.00"},
    ]


def test_invalid_values_return_client_errors(tmp_path, monkeypatch):
    client, _ = make_client(tmp_path, monkeypatch)
    created = client.post(
        "/groups",
        json={"name": "Dinner", "participants": ["Asha", "Dev"]},
    )
    group_id = created.json()["id"]

    bad_amount = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "10.999", "description": "bad"},
    )
    unknown = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Rhea", "amount": "10.00", "description": "bad"},
    )
    blank_payer = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": " ", "amount": "10.00", "description": "bad"},
    )
    blank_participant = client.post(
        "/groups",
        json={"name": "Dinner", "participants": ["Asha", " "]},
    )

    for response in (
        bad_amount,
        unknown,
        blank_payer,
        blank_participant,
    ):
        assert response.status_code in (400, 422)
        assert response.status_code != 500


def test_missing_group_everywhere_returns_404(tmp_path, monkeypatch):
    client, _ = make_client(tmp_path, monkeypatch)

    read = client.get("/groups/99999")
    expense = client.post(
        "/groups/99999/expenses",
        json={"payer": "Asha", "amount": "10.00", "description": "Dinner"},
    )
    settlement = client.get("/groups/99999/settlement")
    summary = client.get("/groups/99999/summary")

    assert read.status_code == 404
    assert expense.status_code == 404
    assert settlement.status_code == 404
    assert summary.status_code == 404


def test_pay_only_for_self_creates_no_transfer(tmp_path, monkeypatch):
    client, _ = make_client(tmp_path, monkeypatch)
    created = client.post(
        "/groups",
        json={"name": "Solo", "participants": ["Asha"]},
    )
    group_id = created.json()["id"]
    client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "25.00", "description": "Lunch"},
    )

    settlement = client.get(f"/groups/{group_id}/settlement")

    assert settlement.status_code == 200
    assert settlement.json() == {"transfers": []}


def test_database_and_models_cover_persistence(tmp_path, monkeypatch):
    db_path = os.path.join(tmp_path, "database.db")
    monkeypatch.setenv("SPLITBILL_DB", db_path)

    group_id = insert_group("O'Brien Dinner", ["O'Brien", "Asha"])
    expense_id = insert_expense(
        group_id,
        "O'Brien",
        "20.00",
        "O'Brien's dinner",
        ["O'Brien", "Asha"],
    )

    assert get_group(group_id)["participants"] == ["O'Brien", "Asha"]
    assert list_expenses(group_id)[0]["id"] == expense_id
    assert get_group(999999) is None
    assert group_payload(group_id, "Dinner", ["Asha"])["id"] == group_id
    assert expense_payload(expense_id, "Asha", "1.00", "Lunch", ["Asha"])["id"] == expense_id
    assert transfer_payload("Asha", "Dev", "2.00")["amount"] == "2.00"


def test_currency_config_and_formatting(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "currency.db"))
    monkeypatch.setenv("SPLITBILL_CURRENCY", "₹")

    assert parse_money("12.34") > 0
    assert money_to_cents("12.34") == 1234
    assert cents_to_money(1234) == "12.34"
    assert to_float("12.34") == 12.34
    assert round_rupees("12.34") == 12.34
    assert as_money("12.34") == "12.34"
    assert as_money(12.34) == "12.34"
    assert currency_label() == "₹"
    assert database_path().endswith("currency.db")

    invalid_values = ("10.999", "10", "Rs10.00", "0.00", None, 10)
    for invalid in invalid_values:
        try:
            parse_money(invalid)
        except ValueError:
            pass
        else:
            raise AssertionError("invalid amount accepted")

    try:
        to_float(None)
    except ValueError:
        pass
    else:
        raise AssertionError("invalid float accepted")


def test_settlement_helpers_and_summary(monkeypatch):
    expenses = [
        {
            "payer": "Asha",
            "amount": "100.00",
            "participants": ["Asha", "Dev", "Rhea"],
        },
    ]
    balances = balances_for(expenses, ["Asha", "Dev", "Rhea"])
    assert balances == {"Asha": 6600, "Dev": -3300, "Rhea": -3300}
    assert settle(expenses, ["Asha", "Dev", "Rhea"]) == [
        {"from": "Dev", "to": "Asha", "amount": "33.00"},
        {"from": "Rhea", "to": "Asha", "amount": "33.00"},
    ]
    assert format_summary("Dinner", []) == "Dinner is settled"
    assert "Asha" in format_summary(
        "Dinner",
        [{"from": "Dev", "to": "Asha", "amount": "33.00"}],
    )


def test_exception_decorator_handles_value_and_lookup():
    @swallow
    def invalid():
        raise ValueError("bad")

    @swallow
    def missing():
        raise LookupError("missing")

    @swallow
    def broken():
        raise RuntimeError("broken")

    assert invalid().status_code == 422
    assert missing().status_code == 404
    assert broken().status_code == 500
