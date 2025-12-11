from django.db import models
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.utils import timezone


class TenantManager(models.Manager):
    """Manager that automatically filters by tenant"""

    def get_queryset(self):
        from .middleware import get_current_tenant
        queryset = super().get_queryset()
        tenant = get_current_tenant()
        if tenant:
            return queryset.filter(tenant=tenant)
        return queryset


class Tenant(models.Model):
    """
    Represents a hotel/property in the multi-tenant system.
    Each tenant is isolated from others at the application level.
    """
    name = models.CharField(max_length=255, help_text="Hotel/Property name")
    slug = models.SlugField(unique=True, help_text="URL-friendly identifier")
    subdomain = models.CharField(max_length=63, unique=True, help_text="Subdomain for this tenant")
    contact_email = models.EmailField()
    contact_phone = models.CharField(max_length=20, blank=True)
    address = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'tenants'
        ordering = ['name']

    def __str__(self):
        return self.name


class TenantAwareModel(models.Model):
    """Abstract base model for all tenant-aware models"""
    tenant = models.ForeignKey(
        Tenant,
        on_delete=models.CASCADE,
        related_name='%(class)s_set',
        db_index=True
    )

    objects = TenantManager()
    all_objects = models.Manager()  # Unfiltered manager for admin/superuser

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        from .middleware import get_current_tenant
        if not self.tenant_id:
            tenant = get_current_tenant()
            if not tenant:
                raise ValidationError("Tenant context is required")
            self.tenant = tenant
        super().save(*args, **kwargs)


class RoomType(models.TextChoices):
    SINGLE = 'SINGLE', 'Single Room'
    DOUBLE = 'DOUBLE', 'Double Room'
    SUITE = 'SUITE', 'Suite'
    DELUXE = 'DELUXE', 'Deluxe Room'
    EXECUTIVE = 'EXECUTIVE', 'Executive Suite'


class RoomStatus(models.TextChoices):
    AVAILABLE = 'AVAILABLE', 'Available'
    OCCUPIED = 'OCCUPIED', 'Occupied'
    MAINTENANCE = 'MAINTENANCE', 'Under Maintenance'
    CLEANING = 'CLEANING', 'Being Cleaned'
    RESERVED = 'RESERVED', 'Reserved'


class Room(TenantAwareModel):
    """Hotel room model with tenant isolation"""
    room_number = models.CharField(max_length=10)
    room_type = models.CharField(
        max_length=20,
        choices=RoomType.choices,
        default=RoomType.SINGLE
    )
    status = models.CharField(
        max_length=20,
        choices=RoomStatus.choices,
        default=RoomStatus.AVAILABLE
    )
    floor = models.IntegerField()
    capacity = models.IntegerField(default=2, help_text="Maximum number of guests")
    price_per_night = models.DecimalField(max_digits=10, decimal_places=2)
    description = models.TextField(blank=True)
    amenities = models.JSONField(default=list, blank=True, help_text="List of room amenities")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'rooms'
        unique_together = [['tenant', 'room_number']]
        ordering = ['floor', 'room_number']
        indexes = [
            models.Index(fields=['tenant', 'status']),
            models.Index(fields=['tenant', 'room_type']),
        ]

    def __str__(self):
        return f"Room {self.room_number} - {self.get_room_type_display()}"

    def is_available(self):
        """Check if room is available for booking"""
        return self.status == RoomStatus.AVAILABLE and self.is_active


class ReservationStatus(models.TextChoices):
    PENDING = 'PENDING', 'Pending'
    CONFIRMED = 'CONFIRMED', 'Confirmed'
    CHECKED_IN = 'CHECKED_IN', 'Checked In'
    CHECKED_OUT = 'CHECKED_OUT', 'Checked Out'
    CANCELLED = 'CANCELLED', 'Cancelled'
    NO_SHOW = 'NO_SHOW', 'No Show'


class Reservation(TenantAwareModel):
    """Room reservation/booking model"""
    room = models.ForeignKey(
        Room,
        on_delete=models.PROTECT,
        related_name='reservations'
    )
    guest_name = models.CharField(max_length=255)
    guest_email = models.EmailField()
    guest_phone = models.CharField(max_length=20)
    guest_id_number = models.CharField(max_length=50, blank=True, help_text="ID/Passport number")

    check_in_date = models.DateField()
    check_out_date = models.DateField()
    actual_check_in = models.DateTimeField(null=True, blank=True)
    actual_check_out = models.DateTimeField(null=True, blank=True)

    number_of_guests = models.IntegerField(default=1)
    status = models.CharField(
        max_length=20,
        choices=ReservationStatus.choices,
        default=ReservationStatus.PENDING
    )

    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    paid_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    special_requests = models.TextField(blank=True)
    notes = models.TextField(blank=True, help_text="Internal staff notes")

    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_reservations'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'reservations'
        ordering = ['-check_in_date', '-created_at']
        indexes = [
            models.Index(fields=['tenant', 'status']),
            models.Index(fields=['tenant', 'check_in_date']),
            models.Index(fields=['tenant', 'check_out_date']),
            models.Index(fields=['room', 'check_in_date', 'check_out_date']),
        ]

    def __str__(self):
        return f"Reservation #{self.id} - {self.guest_name} - Room {self.room.room_number}"

    def clean(self):
        """Validate reservation data"""
        if self.check_in_date and self.check_out_date:
            if self.check_out_date <= self.check_in_date:
                raise ValidationError("Check-out date must be after check-in date")

        if self.number_of_guests > self.room.capacity:
            raise ValidationError(f"Number of guests exceeds room capacity ({self.room.capacity})")

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def nights(self):
        """Calculate number of nights"""
        if self.check_in_date and self.check_out_date:
            return (self.check_out_date - self.check_in_date).days
        return 0

    @property
    def balance_due(self):
        """Calculate remaining balance"""
        return self.total_amount - self.paid_amount

    def is_active(self):
        """Check if reservation is currently active"""
        return self.status in [
            ReservationStatus.CONFIRMED,
            ReservationStatus.CHECKED_IN
        ]

    def can_check_in(self):
        """Check if guest can check in now"""
        if self.status != ReservationStatus.CONFIRMED:
            return False
        today = timezone.now().date()
        return self.check_in_date <= today

    def can_check_out(self):
        """Check if guest can check out"""
        return self.status == ReservationStatus.CHECKED_IN
