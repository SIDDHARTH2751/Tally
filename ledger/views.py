from decimal import Decimal, ROUND_HALF_UP
from django import forms
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.shortcuts import render, get_object_or_404, redirect
from .models import Group, Expense, ExpenseSplit
from .services import get_group_balances, get_simplified_debts


class ExpenseForm(forms.Form):
    description = forms.CharField(max_length=255)
    amount = forms.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0.01'))


@login_required
def group_list(request):
    groups = request.user.groups_joined.all()
    return render(request, 'ledger/group_list.html', {'groups': groups})


@login_required
def group_detail(request, group_id):
    group = get_object_or_404(Group, id=group_id, members=request.user)

    balances = get_group_balances(group)
    user_map = User.objects.in_bulk(balances.keys())
    balance_list = [
        {'user': user_map[uid], 'amount': amount}
        for uid, amount in balances.items()
    ]

    debts = get_simplified_debts(group)
    expenses = group.expenses.all().order_by('-date')

    context = {
        'group': group,
        'balances': balance_list,
        'debts': debts,
        'expenses': expenses,
    }
    return render(request, 'ledger/group_detail.html', context)


@login_required
def add_expense(request, group_id):
    group = get_object_or_404(Group, id=group_id, members=request.user)

    if request.method == 'POST':
        form = ExpenseForm(request.POST)
        if form.is_valid():
            description = form.cleaned_data['description']
            amount = form.cleaned_data['amount']

            expense = Expense.objects.create(
                group=group,
                paid_by=request.user,
                description=description,
                amount=amount,
                split_type=Expense.SPLIT_EQUAL,
            )

            members = list(group.members.all())
            share = (amount / len(members)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            running_total = Decimal('0.00')

            for i, member in enumerate(members):
                if i == len(members) - 1:
                    this_share = amount - running_total
                else:
                    this_share = share
                    running_total += share
                ExpenseSplit.objects.create(expense=expense, user=member, amount_owed=this_share)

            return redirect('ledger:group_detail', group_id=group.id)
    else:
        form = ExpenseForm()

    return render(request, 'ledger/add_expense.html', {'form': form, 'group': group})