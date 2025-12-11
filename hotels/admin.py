from django.contrib import admin
from .models import (
    Tenant, Room, Reservation, RoomStatus, ReservationStatus,
    UserProfile, HousekeepingTask, Payment, Invoice, AuditLog
)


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


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'tenant', 'role', 'is_active', 'created_at']
    list_filter = ['tenant', 'role', 'is_active']
    search_fields = ['user__username', 'user__email', 'user__first_name', 'user__last_name']


@admin.register(HousekeepingTask)
class HousekeepingTaskAdmin(admin.ModelAdmin):
    list_display = [
        'room', 'task_type', 'priority', 'status',
        'assigned_to', 'scheduled_for', 'created_at'
    ]
    list_filter = ['tenant', 'task_type', 'priority', 'status', 'scheduled_for']
    search_fields = ['room__room_number', 'description', 'assigned_to__username']
    readonly_fields = ['created_at', 'updated_at']


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'reservation', 'amount', 'payment_method',
        'payment_type', 'status', 'processed_by', 'created_at'
    ]
    list_filter = ['tenant', 'payment_method', 'payment_type', 'status', 'created_at']
    search_fields = ['reservation__guest_name', 'transaction_id', 'reference_number']
    readonly_fields = ['created_at', 'updated_at']


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = [
        'invoice_number', 'reservation', 'status',
        'total_amount', 'issued_by', 'created_at'
    ]
    list_filter = ['tenant', 'status', 'issued_at']
    search_fields = ['invoice_number', 'reservation__guest_name']
    readonly_fields = ['created_at', 'updated_at']


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = [
        'created_at', 'user', 'action', 'content_type',
        'object_id', 'object_repr', 'ip_address'
    ]
    list_filter = ['tenant', 'action', 'content_type', 'created_at']
    search_fields = ['user__username', 'object_repr', 'ip_address']
    readonly_fields = ['created_at']

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
