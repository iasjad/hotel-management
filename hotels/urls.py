from django.urls import path
from . import views

urlpatterns = [
    path('select-hotel/', views.select_hotel, name='select_hotel'),
    path('', views.dashboard, name='dashboard'),

    path('rooms/', views.room_list, name='room_list'),
    path('rooms/<int:room_id>/', views.room_detail, name='room_detail'),
    path('rooms/<int:room_id>/update-status/', views.room_update_status, name='room_update_status'),

    path('reservations/', views.reservation_list, name='reservation_list'),
    path('reservations/create/', views.reservation_create, name='reservation_create'),
    path('reservations/<int:reservation_id>/', views.reservation_detail, name='reservation_detail'),
    path('reservations/<int:reservation_id>/checkin/', views.reservation_checkin, name='reservation_checkin'),
    path('reservations/<int:reservation_id>/checkout/', views.reservation_checkout, name='reservation_checkout'),
    path('reservations/<int:reservation_id>/cancel/', views.reservation_cancel, name='reservation_cancel'),
]
