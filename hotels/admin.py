from django.contrib import admin
from .models import Tenant, Room, Reservation, RoomStatus, ReservationStatus


@admin.register(Tenant)
class TenantAdmin(admin.ModelAdmin):
    list_display = ['name', 'subdomain', 'contact_email', 'is_active', 'created_at']
    list_filter = ['is_active', 'created_at']
    search_fields = ['name', 'subdomain', 'contact_email']
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    list_display = ['room_number', 'tenant', 'room_type', 'status', 'floor', 'price_per_night', 'is_active']
    list_filter = ['tenant', 'room_type', 'status', 'floor', 'is_active']
    search_fields = ['room_number', 'tenant__name']
    list_editable = ['status']


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'tenant', 'guest_name', 'room', 'check_in_date',
        'check_out_date', 'status', 'total_amount', 'created_at'
    ]
    list_filter = ['tenant', 'status', 'check_in_date', 'check_out_date']
    search_fields = ['guest_name', 'guest_email', 'guest_phone', 'room__room_number']
    readonly_fields = ['created_at', 'updated_at', 'nights', 'balance_due']
    list_editable = ['status']

    fieldsets = [
        ('Tenant', {'fields': ['tenant']}),
        ('Room Information', {'fields': ['room', 'status']}),
        ('Guest Information', {
            'fields': ['guest_name', 'guest_email', 'guest_phone', 'guest_id_number']
        }),
        ('Reservation Details', {
            'fields': [
                'check_in_date', 'check_out_date',
                'actual_check_in', 'actual_check_out',
                'number_of_guests', 'nights'
            ]
        }),
        ('Financial', {
            'fields': ['total_amount', 'paid_amount', 'balance_due']
        }),
        ('Additional Information', {
            'fields': ['special_requests', 'notes', 'created_by']
        }),
        ('Metadata', {
            'fields': ['created_at', 'updated_at'],
            'classes': ['collapse']
        }),
    ]
