from decimal import Decimal, ROUND_HALF_UP
from django import forms
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.shortcuts import render, get_object_or_404, redirect
from .models import Group, GroupMembership, Expense, ExpenseSplit, Settlement
from .services import get_group_balances, get_simplified_debts, splits_match_expense_total


class ExpenseForm(forms.Form):
    description = forms.CharField(max_length=255)
    amount = forms.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0.01'))
    paid_by = forms.ModelChoiceField(queryset=User.objects.none(), label="Paid by")
    participants = forms.ModelMultipleChoiceField(
        queryset=User.objects.none(),
        widget=forms.CheckboxSelectMultiple,
        label="Split between"
    )

    def __init__(self, *args, group=None, **kwargs):
        super().__init__(*args, **kwargs)
        if group is not None:
            self.fields['paid_by'].queryset = group.members.all()
            self.fields['participants'].queryset = group.members.all()
            self.fields['participants'].initial = group.members.all()


class SettlementForm(forms.Form):
    paid_by = forms.ModelChoiceField(queryset=User.objects.none(), label="Paid by")
    paid_to = forms.ModelChoiceField(queryset=User.objects.none(), label="Paid to")
    amount = forms.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0.01'))

    def __init__(self, *args, group=None, **kwargs):
        super().__init__(*args, **kwargs)
        if group is not None:
            self.fields['paid_by'].queryset = group.members.all()
            self.fields['paid_to'].queryset = group.members.all()

    def clean(self):
        cleaned_data = super().clean()
        paid_by = cleaned_data.get('paid_by')
        paid_to = cleaned_data.get('paid_to')

        if paid_by and paid_to and paid_by == paid_to:
            raise forms.ValidationError("A person can't pay themselves.")

        return cleaned_data


class GroupForm(forms.Form):
    name = forms.CharField(max_length=100, label="Group name")
    members = forms.ModelMultipleChoiceField(
        queryset=User.objects.none(),
        widget=forms.CheckboxSelectMultiple,
        required=False,
        label="Add members"
    )

    def __init__(self, *args, current_user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if current_user is not None:
            self.fields['members'].queryset = User.objects.exclude(id=current_user.id)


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
        form = ExpenseForm(request.POST, group=group)
        if form.is_valid():
            description = form.cleaned_data['description']
            amount = form.cleaned_data['amount']
            paid_by = form.cleaned_data['paid_by']
            participants = list(form.cleaned_data['participants'])

            share = (amount / len(participants)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            running_total = Decimal('0.00')
            calculated_splits = []

            for i, member in enumerate(participants):
                if i == len(participants) - 1:
                    this_share = amount - running_total
                else:
                    this_share = share
                    running_total += share
                calculated_splits.append((member, this_share))

            split_amounts = [s[1] for s in calculated_splits]
            if not splits_match_expense_total(amount, split_amounts):
                form.add_error(None, "Could not split this expense evenly — please contact support.")
                return render(request, 'ledger/add_expense.html', {'form': form, 'group': group})

            expense = Expense.objects.create(
                group=group,
                paid_by=paid_by,
                description=description,
                amount=amount,
                split_type=Expense.SPLIT_EQUAL,
            )

            for member, this_share in calculated_splits:
                ExpenseSplit.objects.create(expense=expense, user=member, amount_owed=this_share)

            return redirect('ledger:group_detail', group_id=group.id)
    else:
        form = ExpenseForm(group=group)

    return render(request, 'ledger/add_expense.html', {'form': form, 'group': group})


@login_required
def add_settlement(request, group_id):
    group = get_object_or_404(Group, id=group_id, members=request.user)

    if request.method == 'POST':
        form = SettlementForm(request.POST, group=group)
        if form.is_valid():
            Settlement.objects.create(
                group=group,
                paid_by=form.cleaned_data['paid_by'],
                paid_to=form.cleaned_data['paid_to'],
                amount=form.cleaned_data['amount'],
            )
            return redirect('ledger:group_detail', group_id=group.id)
    else:
        form = SettlementForm(group=group, initial={'paid_by': request.user})

    return render(request, 'ledger/add_settlement.html', {'form': form, 'group': group})


@login_required
def create_group(request):
    if request.method == 'POST':
        form = GroupForm(request.POST, current_user=request.user)
        if form.is_valid():
            group = Group.objects.create(
                name=form.cleaned_data['name'],
                created_by=request.user
            )
            GroupMembership.objects.create(group=group, user=request.user)

            for member in form.cleaned_data['members']:
                GroupMembership.objects.create(group=group, user=member)

            return redirect('ledger:group_detail', group_id=group.id)
    else:
        form = GroupForm(current_user=request.user)

    return render(request, 'ledger/create_group.html', {'form': form})


def signup(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect('ledger:group_list')
    else:
        form = UserCreationForm()

    return render(request, 'ledger/signup.html', {'form': form})