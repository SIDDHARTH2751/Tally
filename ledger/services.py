from decimal import Decimal


def get_group_balances(group):
    """
    Computes each member's net balance within a group.

    Returns: dict of {user_id: Decimal(net_balance)}
      - Positive balance  -> the group owes this person money
      - Negative balance  -> this person owes the group money
    """
    balances = {}

    # Step 0: start every member at zero, even if they have no expenses yet
    for membership in group.groupmembership_set.all():
        balances[membership.user_id] = Decimal('0.00')

    # Step 1: credit whoever actually PAID for each expense
    for expense in group.expenses.all():
        balances[expense.paid_by_id] = (
            balances.get(expense.paid_by_id, Decimal('0.00')) + expense.amount
        )

    # Step 2: debit each person their SHARE of every expense
    for expense in group.expenses.all():
        for split in expense.splits.all():
            balances[split.user_id] = (
                balances.get(split.user_id, Decimal('0.00')) - split.amount_owed
            )

    # Step 3: apply real-world repayments (Settlements)
    for settlement in group.settlements.all():
        # paid_by handed over cash -> reduces what they owe (or increases credit)
        balances[settlement.paid_by_id] = (
            balances.get(settlement.paid_by_id, Decimal('0.00')) + settlement.amount
        )
        # paid_to received cash -> reduces what they're owed
        balances[settlement.paid_to_id] = (
            balances.get(settlement.paid_to_id, Decimal('0.00')) - settlement.amount
        )

    return balances


from django.contrib.auth.models import User


def get_simplified_debts(group):
    """
    Converts net balances into a minimal list of suggested payments.
    Returns: list of dicts: [{'from_user': User, 'to_user': User, 'amount': Decimal}, ...]
    """
    balances = get_group_balances(group)

    # Fetch all relevant User objects in ONE query, instead of querying
    # inside the loop below (avoiding the classic "N+1 query" performance trap).
    user_map = User.objects.in_bulk(balances.keys())

    creditors = []  # [user_id, amount_owed_to_them]
    debtors = []    # [user_id, amount_they_owe]

    for user_id, balance in balances.items():
        if balance > Decimal('0.00'):
            creditors.append([user_id, balance])
        elif balance < Decimal('0.00'):
            debtors.append([user_id, -balance])  # store as a positive number

    # Greedy: always match the BIGGEST creditor with the BIGGEST debtor first
    creditors.sort(key=lambda x: x[1], reverse=True)
    debtors.sort(key=lambda x: x[1], reverse=True)

    transactions = []
    i, j = 0, 0

    while i < len(debtors) and j < len(creditors):
        debtor_id, debt_amount = debtors[i]
        creditor_id, credit_amount = creditors[j]

        settle_amount = min(debt_amount, credit_amount)

        transactions.append({
            'from_user': user_map[debtor_id],
            'to_user': user_map[creditor_id],
            'amount': settle_amount,
        })

        debtors[i][1] -= settle_amount
        creditors[j][1] -= settle_amount

        if debtors[i][1] == Decimal('0.00'):
            i += 1
        if creditors[j][1] == Decimal('0.00'):
            j += 1

    return transactions

def splits_match_expense_total(expense_amount, splits):
    """
    Returns True if a list of ExpenseSplit amounts sums exactly
    to the expense's total amount. Used as a safety check before
    saving, since Decimal rounding bugs should never silently
    corrupt financial data.
    """
    total_split = sum(split_amount for split_amount in splits)
    return total_split == expense_amount