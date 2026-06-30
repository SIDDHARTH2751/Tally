from django.urls import path
from . import views


app_name = 'ledger'

urlpatterns = [
    path('groups/', views.group_list, name='group_list'),
    path('groups/<int:group_id>/', views.group_detail, name='group_detail'),
    path('groups/<int:group_id>/add-expense/', views.add_expense, name='add_expense'),
    path('signup/', views.signup, name='signup'),
    path('groups/<int:group_id>/add-settlement/', views.add_settlement, name='add_settlement'),
    path('groups/create/', views.create_group, name='create_group'),

]