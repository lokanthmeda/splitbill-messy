from app.currency_utils import cents_to_money, money_to_cents


def balances_for(expenses, members):
    balances = {member: 0 for member in members}
    for expense in expenses:
        amount = money_to_cents(expense["amount"])
        participants = expense["participants"] or list(members)
        whole_rupees = amount // 100
        extra_cents = amount % 100
        base_rupees = whole_rupees // len(participants)
        extra_rupees = whole_rupees % len(participants)

        shares = [
            base_rupees * 100 + (100 if index < extra_rupees else 0)
            for index in range(len(participants))
        ]
        base_cents = extra_cents // len(participants)
        extra_cents_left = extra_cents % len(participants)
        shares = [
            share + base_cents + (1 if index < extra_cents_left else 0)
            for index, share in enumerate(shares)
        ]

        balances[expense["payer"]] = balances[expense["payer"]] + amount
        for person, share in zip(participants, shares, strict=True):
            balances[person] = balances[person] - share
    return balances


def settle(expenses, members):
    balances = balances_for(expenses, members)
    debtors = [(-balances[name], name) for name in members if balances[name] < 0]
    creditors = [(balances[name], name) for name in members if balances[name] > 0]
    transfers = []
    i = 0
    j = 0
    while i < len(debtors) and j < len(creditors):
        owed, debtor = debtors[i]
        due, creditor = creditors[j]
        paid = min(owed, due)
        rendered = cents_to_money(paid)
        transfers.append({"from": debtor, "to": creditor, "amount": rendered})
        owed = owed - paid
        due = due - paid
        debtors[i] = (owed, debtor)
        creditors[j] = (due, creditor)
        if owed <= 0:
            i += 1
        if due <= 0:
            j += 1
    return transfers
