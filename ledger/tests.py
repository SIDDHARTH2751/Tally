from decimal import Decimal
from django.test import TestCase
from django.contrib.auth.models import User
from .models import Group, GroupMembership, Expense, ExpenseSplit, Settlement
from .services import get_group_balances, get_simplified_debts


class BalanceCalculationTests(TestCase):

    def setUp(self):
        """
        Runs automatically before EVERY test method below, giving each one
        a clean, identical starting point — 4 users, 1 group, no expenses yet.
        """
        self.alice = User.objects.create_user(username='alice', password='testpass123')
        self.bob = User.objects.create_user(username='bob', password='testpass123')
        self.carol = User.objects.create_user(username='carol', password='testpass123')
        self.you = User.objects.create_user(username='you', password='testpass123')

        self.group = Group.objects.create(name='Weekend Trip', created_by=self.you)
        for user in [self.alice, self.bob, self.carol, self.you]:
            GroupMembership.objects.create(group=self.group, user=user)

    def test_equal_split_balances_correctly(self):
        expense = Expense.objects.create(
            group=self.group, paid_by=self.alice, description='Hotel',
            amount=Decimal('4000.00'), split_type='EQUAL'
        )
        for user in [self.alice, self.bob, self.carol, self.you]:
            ExpenseSplit.objects.create(expense=expense, user=user, amount_owed=Decimal('1000.00'))

        balances = get_group_balances(self.group)

        self.assertEqual(balances[self.alice.id], Decimal('3000.00'))
        self.assertEqual(balances[self.bob.id], Decimal('-1000.00'))
        self.assertEqual(balances[self.carol.id], Decimal('-1000.00'))
        self.assertEqual(balances[self.you.id], Decimal('-1000.00'))

    def test_balances_always_sum_to_zero(self):
        """The books must always balance — total credits = total debits, no matter the data."""
        expense = Expense.objects.create(
            group=self.group, paid_by=self.bob, description='Dinner',
            amount=Decimal('900.00'), split_type='EQUAL'
        )
        ExpenseSplit.objects.create(expense=expense, user=self.bob, amount_owed=Decimal('300.00'))
        ExpenseSplit.objects.create(expense=expense, user=self.carol, amount_owed=Decimal('300.00'))
        ExpenseSplit.objects.create(expense=expense, user=self.you, amount_owed=Decimal('300.00'))

        balances = get_group_balances(self.group)
        self.assertEqual(sum(balances.values()), Decimal('0.00'))

    def test_settlement_reduces_balance(self):
        expense = Expense.objects.create(
            group=self.group, paid_by=self.alice, description='Hotel',
            amount=Decimal('2000.00'), split_type='EQUAL'
        )
        ExpenseSplit.objects.create(expense=expense, user=self.alice, amount_owed=Decimal('1000.00'))
        ExpenseSplit.objects.create(expense=expense, user=self.bob, amount_owed=Decimal('1000.00'))

        Settlement.objects.create(
            group=self.group, paid_by=self.bob, paid_to=self.alice, amount=Decimal('500.00')
        )

        balances = get_group_balances(self.group)
        self.assertEqual(balances[self.alice.id], Decimal('500.00'))
        self.assertEqual(balances[self.bob.id], Decimal('-500.00'))

    def test_simplified_debts_produces_correct_transactions(self):
        expense = Expense.objects.create(
            group=self.group, paid_by=self.alice, description='Hotel',
            amount=Decimal('4000.00'), split_type='EQUAL'
        )
        for user in [self.alice, self.bob, self.carol, self.you]:
            ExpenseSplit.objects.create(expense=expense, user=user, amount_owed=Decimal('1000.00'))

        debts = get_simplified_debts(self.group)

        self.assertEqual(len(debts), 3)  # bob, carol, you each owe alice separately
        for d in debts:
            self.assertEqual(d['to_user'], self.alice)
            self.assertEqual(d['amount'], Decimal('1000.00'))

    def test_splits_validation_catches_mismatch(self):
        from .services import splits_match_expense_total

        # Correct case
        self.assertTrue(splits_match_expense_total(Decimal('100.00'), [Decimal('50.00'), Decimal('50.00')]))

        # Broken case — should be caught
        self.assertFalse(splits_match_expense_total(Decimal('100.00'), [Decimal('40.00'), Decimal('50.00')]))