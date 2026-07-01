from django.urls import path
from . import views

urlpatterns = [
    path('', views.home_view, name='home'),
    path('signup/', views.signup_view, name='signup'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('dashboard/', views.dashboard_view, name='dashboard'),
    path('add_transaction/', views.add_transaction_view, name='add_transaction'),
    path('edit_transaction/<int:pk>/', views.edit_transaction_view, name='edit_transaction'),
    path('delete_transaction/<int:pk>/', views.delete_transaction_view, name='delete_transaction'),
    path('report/', views.report_view, name='report'),
    path('budget/', views.budget_view, name='budget'),
]
