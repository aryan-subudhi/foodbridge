from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('profile/setup/', views.profile_setup, name='profile_setup'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('donations/new/', views.create_donation, name='create_donation'),
    path('donations/<int:donation_id>/request/', views.request_pickup, name='request_pickup'),
    path('donations/<int:donation_id>/cancel/', views.cancel_donation, name='cancel_donation'),
    path('requests/<int:request_id>/confirm/', views.confirm_request, name='confirm_request'),
    path('requests/<int:request_id>/decline/', views.decline_request, name='decline_request'),
    path('requests/<int:request_id>/collect/', views.mark_collected, name='mark_collected'),
    path('impact/', views.impact_view, name='impact'),
]
