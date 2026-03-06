# accounts/urls.py (update or add)
from django.urls import path
from .views import (
    SignupView,
    check_email,
    login_view,
    dashboard_view,
    logout_view,
)

app_name = 'accounts'

urlpatterns = [
    path('signup/', SignupView.as_view(), name='signup'),
    path('check-email/', check_email, name='check_email'),
    path('login/', login_view, name='login'),
    path('dashboard/', dashboard_view, name='dashboard'),
    path('logout/', logout_view, name='logout'),
]