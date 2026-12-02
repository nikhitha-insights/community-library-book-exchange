from django.urls import path

from . import views

urlpatterns = [
    path('', views.home_view, name='home'),
    path('books/', views.book_list, name='book_list'),
    path('books/create/', views.book_create, name='book_create'),
    path('books/<int:pk>/', views.book_detail, name='book_detail'),
    path('books/<int:pk>/edit/', views.book_update, name='book_update'),
    path('books/<int:pk>/delete/', views.book_delete, name='book_delete'),
    path('books/<int:pk>/request/', views.request_book, name='request_book'),
    path('profile/requests/<int:pk>/accept/', views.accept_book_request, name='accept_book_request'),
    path('profile/requests/<int:pk>/reject/', views.reject_book_request, name='reject_book_request'),
    path('signup/', views.signup_view, name='signup'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('profile/', views.profile_view, name='profile'),
    path('profile/remove-photo/', views.profile_remove_photo, name='profile_remove_photo'),
]
