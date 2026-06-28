from ledger.models import Group
from ledger.services import get_simplified_debts

group = Group.objects.get(name='Weekend Trip')
debts = get_simplified_debts(group)

for d in debts:
    print(f"{d['from_user'].username} should pay {d['to_user'].username} Rs.{d['amount']}")