from django.db import models
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.db.models import Q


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

            # Check for booking conflicts
            if self.room and not self.check_availability(
                self.room,
                self.check_in_date,
                self.check_out_date,
                exclude_reservation_id=self.id
            ):
                raise ValidationError("Room is not available for selected dates")

        if self.room and self.number_of_guests > self.room.capacity:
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

    @staticmethod
    def check_availability(room, check_in, check_out, exclude_reservation_id=None):
        """
        Check if room is available for given date range.
        Returns True if available, False if conflict exists.

        Conflict logic: Any reservation overlaps if:
        check_in < existing_checkout AND check_out > existing_checkin
        """
        conflicting = Reservation.objects.filter(
            room=room,
            status__in=[
                ReservationStatus.CONFIRMED,
                ReservationStatus.CHECKED_IN,
                ReservationStatus.PENDING
            ]
        ).filter(
            Q(check_in_date__lt=check_out, check_out_date__gt=check_in)
        )

        if exclude_reservation_id:
            conflicting = conflicting.exclude(id=exclude_reservation_id)

        return not conflicting.exists()


# ============================================================================
# USER AUTHENTICATION & ROLES
# ============================================================================

class UserRole(models.TextChoices):
    ADMIN = 'ADMIN', 'Administrator'
    MANAGER = 'MANAGER', 'Manager'
    FRONT_DESK = 'FRONT_DESK', 'Front Desk Staff'
    HOUSEKEEPING = 'HOUSEKEEPING', 'Housekeeping Staff'


class UserProfile(TenantAwareModel):
    """
    Links Django User to Tenant with role-based access.
    Users can have different roles in different tenants.
    """
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='profiles'
    )
    role = models.CharField(max_length=20, choices=UserRole.choices)
    phone = models.CharField(max_length=20, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'user_profiles'
        unique_together = [['tenant', 'user']]
        indexes = [
            models.Index(fields=['tenant', 'user']),
            models.Index(fields=['tenant', 'role']),
        ]

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} - {self.get_role_display()} @ {self.tenant.name}"


# ============================================================================
# HOUSEKEEPING MANAGEMENT
# ============================================================================

class TaskType(models.TextChoices):
    CLEANING = 'CLEANING', 'Room Cleaning'
    MAINTENANCE = 'MAINTENANCE', 'Maintenance'
    INSPECTION = 'INSPECTION', 'Room Inspection'
    TURNDOWN = 'TURNDOWN', 'Turndown Service'
    DEEP_CLEAN = 'DEEP_CLEAN', 'Deep Cleaning'


class TaskStatus(models.TextChoices):
    PENDING = 'PENDING', 'Pending'
    IN_PROGRESS = 'IN_PROGRESS', 'In Progress'
    COMPLETED = 'COMPLETED', 'Completed'
    BLOCKED = 'BLOCKED', 'Blocked'


class TaskPriority(models.TextChoices):
    LOW = 'LOW', 'Low'
    MEDIUM = 'MEDIUM', 'Medium'
    HIGH = 'HIGH', 'High'
    URGENT = 'URGENT', 'Urgent'


class HousekeepingTask(TenantAwareModel):
    """Task assigned to housekeeping staff for room maintenance"""
    room = models.ForeignKey(
        Room,
        on_delete=models.CASCADE,
        related_name='housekeeping_tasks'
    )
    task_type = models.CharField(max_length=20, choices=TaskType.choices)
    priority = models.CharField(
        max_length=10,
        choices=TaskPriority.choices,
        default=TaskPriority.MEDIUM
    )
    status = models.CharField(
        max_length=20,
        choices=TaskStatus.choices,
        default=TaskStatus.PENDING
    )

    assigned_to = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_tasks'
    )
    assigned_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name='created_tasks'
    )

    description = models.TextField(blank=True)
    notes = models.TextField(blank=True, help_text="Staff notes and comments")

    scheduled_for = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    estimated_duration = models.IntegerField(
        default=30,
        help_text="Estimated duration in minutes"
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'housekeeping_tasks'
        ordering = ['-priority', 'scheduled_for', '-created_at']
        indexes = [
            models.Index(fields=['tenant', 'status']),
            models.Index(fields=['tenant', 'assigned_to', 'status']),
            models.Index(fields=['room', 'status']),
            models.Index(fields=['scheduled_for']),
        ]

    def __str__(self):
        return f"{self.get_task_type_display()} - Room {self.room.room_number} ({self.get_status_display()})"


# ============================================================================
# PAYMENT PROCESSING
# ============================================================================

class PaymentMethod(models.TextChoices):
    CASH = 'CASH', 'Cash'
    CREDIT_CARD = 'CREDIT_CARD', 'Credit Card'
    DEBIT_CARD = 'DEBIT_CARD', 'Debit Card'
    BANK_TRANSFER = 'BANK_TRANSFER', 'Bank Transfer'
    ONLINE = 'ONLINE', 'Online Payment'


class PaymentStatus(models.TextChoices):
    PENDING = 'PENDING', 'Pending'
    COMPLETED = 'COMPLETED', 'Completed'
    FAILED = 'FAILED', 'Failed'
    REFUNDED = 'REFUNDED', 'Refunded'


class PaymentType(models.TextChoices):
    DEPOSIT = 'DEPOSIT', 'Deposit'
    FULL_PAYMENT = 'FULL_PAYMENT', 'Full Payment'
    PARTIAL_PAYMENT = 'PARTIAL_PAYMENT', 'Partial Payment'
    REFUND = 'REFUND', 'Refund'


class Payment(TenantAwareModel):
    """Payment transaction for a reservation"""
    reservation = models.ForeignKey(
        Reservation,
        on_delete=models.PROTECT,
        related_name='payments'
    )

    amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_method = models.CharField(max_length=20, choices=PaymentMethod.choices)
    payment_type = models.CharField(max_length=20, choices=PaymentType.choices)
    status = models.CharField(
        max_length=20,
        choices=PaymentStatus.choices,
        default=PaymentStatus.PENDING
    )

    transaction_id = models.CharField(
        max_length=100,
        blank=True,
        help_text="External payment gateway ID"
    )
    reference_number = models.CharField(max_length=50, blank=True)

    notes = models.TextField(blank=True)

    processed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name='processed_payments'
    )
    processed_at = models.DateTimeField(null=True, blank=True)

    refund_reason = models.TextField(blank=True)
    refunded_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='refunded_payments'
    )
    refunded_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'payments'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['tenant', 'status']),
            models.Index(fields=['reservation', 'status']),
            models.Index(fields=['processed_at']),
        ]

    def __str__(self):
        return f"Payment #{self.id} - {self.get_payment_type_display()} ${self.amount}"

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        super().save(*args, **kwargs)

        # Update reservation paid_amount
        if is_new and self.status == PaymentStatus.COMPLETED:
            if self.payment_type == PaymentType.REFUND:
                self.reservation.paid_amount -= self.amount
            else:
                self.reservation.paid_amount += self.amount
            self.reservation.save()


# ============================================================================
# INVOICING
# ============================================================================

class InvoiceStatus(models.TextChoices):
    DRAFT = 'DRAFT', 'Draft'
    ISSUED = 'ISSUED', 'Issued'
    PAID = 'PAID', 'Paid'
    CANCELLED = 'CANCELLED', 'Cancelled'


class Invoice(TenantAwareModel):
    """Invoice generated for a reservation"""
    reservation = models.OneToOneField(
        Reservation,
        on_delete=models.CASCADE,
        related_name='invoice'
    )

    invoice_number = models.CharField(max_length=50, unique=True)
    status = models.CharField(
        max_length=20,
        choices=InvoiceStatus.choices,
        default=InvoiceStatus.DRAFT
    )

    # Financial breakdown
    room_charges = models.DecimalField(max_digits=10, decimal_places=2)
    tax_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)

    # Line items stored as JSON for flexibility (room service, minibar, etc.)
    additional_charges = models.JSONField(
        default=list,
        blank=True,
        help_text="Additional charges like minibar, room service, etc."
    )

    notes = models.TextField(blank=True)

    issued_at = models.DateTimeField(null=True, blank=True)
    issued_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name='issued_invoices'
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'invoices'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['tenant', 'status']),
            models.Index(fields=['invoice_number']),
            models.Index(fields=['issued_at']),
        ]

    def __str__(self):
        return f"Invoice {self.invoice_number} - {self.reservation.guest_name}"


# ============================================================================
# AUDIT LOGGING
# ============================================================================

class AuditAction(models.TextChoices):
    CREATE = 'CREATE', 'Created'
    UPDATE = 'UPDATE', 'Updated'
    DELETE = 'DELETE', 'Deleted'
    LOGIN = 'LOGIN', 'Logged In'
    LOGOUT = 'LOGOUT', 'Logged Out'
    CHECK_IN = 'CHECK_IN', 'Checked In'
    CHECK_OUT = 'CHECK_OUT', 'Checked Out'
    PAYMENT = 'PAYMENT', 'Payment Processed'
    REFUND = 'REFUND', 'Refund Issued'


class AuditLog(TenantAwareModel):
    """Audit trail for sensitive operations"""
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    action = models.CharField(max_length=20, choices=AuditAction.choices)

    # Generic foreign key pattern for flexibility
    content_type = models.CharField(
        max_length=100,
        help_text="e.g., 'reservation', 'payment', 'user'"
    )
    object_id = models.IntegerField()
    object_repr = models.CharField(
        max_length=200,
        help_text="String representation of object"
    )

    changes = models.JSONField(
        default=dict,
        blank=True,
        help_text="What changed"
    )
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=255, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'audit_logs'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['tenant', 'created_at']),
            models.Index(fields=['user', 'created_at']),
            models.Index(fields=['content_type', 'object_id']),
        ]

    def __str__(self):
        return f"{self.get_action_display()} - {self.content_type} #{self.object_id} by {self.user}"
