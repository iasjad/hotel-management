from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    # Authentication
    path('login/', views.custom_login, name='login'),
    path('logout/', auth_views.LogoutView.as_view(next_page='login'), name='logout'),

    # Hotel selection and dashboard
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
    path('reservations/check-availability/', views.check_room_availability, name='check_room_availability'),
    path('reservations/<int:reservation_id>/checkin-wizard/', views.checkin_wizard, name='checkin_wizard'),
    path('reservations/<int:reservation_id>/checkout-wizard/', views.checkout_wizard, name='checkout_wizard'),

    # Payment processing
    path('reservations/<int:reservation_id>/payment/', views.process_payment, name='process_payment'),
    path('payments/', views.payment_list, name='payment_list'),
    path('payments/<int:payment_id>/refund/', views.process_refund, name='process_refund'),

    # Invoice management
    path('reservations/<int:reservation_id>/generate-invoice/', views.generate_invoice, name='generate_invoice'),
    path('invoices/', views.invoice_list, name='invoice_list'),
    path('invoices/<int:invoice_id>/', views.invoice_detail, name='invoice_detail'),

    # Housekeeping management
    path('housekeeping/', views.housekeeping_dashboard, name='housekeeping_dashboard'),
    path('housekeeping/my-tasks/', views.my_tasks, name='my_tasks'),
    path('housekeeping/tasks/create/', views.task_create, name='task_create'),
    path('housekeeping/tasks/<int:task_id>/start/', views.task_start, name='task_start'),
    path('housekeeping/tasks/<int:task_id>/complete/', views.task_complete, name='task_complete'),
    path('housekeeping/tasks/<int:task_id>/assign/', views.task_assign, name='task_assign'),
]
