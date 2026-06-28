#Phase 1-1
from django.contrib import admin
from .models import Group, GroupMembership


admin.site.register(Group)
admin.site.register(GroupMembership)
# Register your models here.

#Phase 1-2

from .models import Expense, ExpenseSplit

admin.site.register(Expense)
admin.site.register(ExpenseSplit)

#Phase 1-3

from .models import Settlement

admin.site.register(Settlement)
