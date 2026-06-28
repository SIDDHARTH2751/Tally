from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone

#Phase 1-2

class Group(models.Model):
    """
    A shared context for expenses, e.g. "Goa Trip 2026" or "Flatmates".
    """
    name = models.CharField(max_length=100)
    created_by = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='groups_created'
    )
    created_at = models.DateTimeField(default=timezone.now)

    # Members linked via GroupMembership (not a plain M2M) so we can
    # store extra data per-membership, like joined_at.
    members = models.ManyToManyField(
        User,
        through='GroupMembership',
        related_name='groups_joined'
    )

    def __str__(self):
        return self.name
    
class GroupMembership(models.Model):
    """
    The 'through' table linking a User to a Group.
    """
    group = models.ForeignKey(Group, on_delete=models.CASCADE)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    joined_at = models.DateTimeField(default=timezone.now)

    class Meta:
        unique_together = ('group', 'user')  # can't join the same group twice

    def __str__(self):
        return f"{self.user.username} in {self.group.name}"
    
#Phase 1-2

class Expense(models.Model):
    SPLIT_EQUAL = 'EQUAL'
    SPLIT_EXACT = 'EXACT'
    SPLIT_PERCENT = 'PERCENT'
    SPLIT_TYPE_CHOICES = [
        (SPLIT_EQUAL, 'Equal'),
        (SPLIT_EXACT, 'Exact Amount'),
        (SPLIT_PERCENT, 'Percentage'),
    ]

    group = models.ForeignKey(
        Group,
        on_delete=models.CASCADE,
        related_name='expenses',
        null=True,
        blank=True,
        help_text="Leave blank for a personal (non-group) expense."
    )
    paid_by = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='expenses_paid'
    )
    description = models.CharField(max_length=255)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    split_type = models.CharField(
        max_length=10,
        choices=SPLIT_TYPE_CHOICES,
        default=SPLIT_EQUAL
    )
    date = models.DateField(default=timezone.now)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.description} - ₹{self.amount}"

class ExpenseSplit(models.Model):
    """
    One row per person involved in an Expense, recording their share.
    """
    expense = models.ForeignKey(
        Expense,
        on_delete=models.CASCADE,
        related_name='splits'
    )
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    amount_owed = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        unique_together = ('expense', 'user')  # one split row per person per expense

    def __str__(self):
        return f"{self.user.username} owes ₹{self.amount_owed} for {self.expense.description}"
    
#Phase 1-3

class Settlement(models.Model):
    """
    Records an actual payment made to clear (part of) a debt between two users.
    e.g. "Bob paid Alice ₹400"
    """
    group = models.ForeignKey(
        Group,
        on_delete=models.CASCADE,
        related_name='settlements',
        null=True,
        blank=True,
        help_text="Leave blank if this settlement isn't tied to a specific group."
    )
    paid_by = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='settlements_made'
    )
    paid_to = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='settlements_received'
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    date = models.DateField(default=timezone.now)
    note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.paid_by.username} → {self.paid_to.username}: ₹{self.amount}"