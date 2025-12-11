from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth import authenticate, login
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.views.decorators.http import require_http_methods
from django.utils import timezone
from django.db.models import Q, Count
from django.core.cache import cache
from datetime import date, timedelta
from decimal import Decimal

from .models import (
    Tenant, Room, Reservation, RoomStatus, ReservationStatus,
    Payment, PaymentMethod, PaymentStatus, PaymentType,
    Invoice, InvoiceStatus,
    HousekeepingTask, TaskType, TaskStatus, TaskPriority
)
from .tasks import send_reservation_notification
from .permissions import any_staff, front_desk_or_higher, manager_or_admin, housekeeping_access
from .utils import log_audit, generate_invoice_number
from .models import AuditAction


def custom_login(request):
    """Custom login view with tenant information"""
    if request.user.is_authenticated:
        return redirect('select_hotel')

    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)

        if user is not None:
            login(request, user)
            next_url = request.GET.get('next', 'select_hotel')
            return redirect(next_url)
        else:
            messages.error(request, 'Invalid username or password.')

    # Get all active tenants to display in the login page
    tenants = Tenant.objects.filter(is_active=True).order_by('name')

    return render(request, 'hotels/login.html', {
        'tenants': tenants,
    })


@login_required
def select_hotel(request):
    """Allow staff to select which hotel/property they're managing"""
    if request.method == 'POST':
        tenant_id = request.POST.get('tenant_id')
        try:
            tenant = Tenant.objects.get(id=tenant_id, is_active=True)
            request.session['tenant_id'] = tenant.id

            # Auto-create ADMIN profile for superusers if it doesn't exist
            if request.user.is_superuser:
                from .models import UserProfile, UserRole
                # Check if profile already exists first
                if not UserProfile.objects.filter(tenant=tenant, user=request.user).exists():
                    UserProfile.objects.create(
                        tenant=tenant,
                        user=request.user,
                        role=UserRole.ADMIN,
                        is_active=True
                    )
                    messages.info(request, f'Admin profile created for {tenant.name}')

            messages.success(request, f'Now managing: {tenant.name}')
            return redirect('dashboard')
        except Tenant.DoesNotExist:
            messages.error(request, 'Invalid hotel selection')

    # Get tenants where user has access, or all tenants for superusers
    if request.user.is_superuser:
        tenants = Tenant.objects.filter(is_active=True)
    else:
        from .models import UserProfile
        tenant_ids = UserProfile.objects.filter(
            user=request.user,
            is_active=True
        ).values_list('tenant_id', flat=True)
        tenants = Tenant.objects.filter(id__in=tenant_ids, is_active=True)

    return render(request, 'hotels/select_hotel.html', {'tenants': tenants})


@any_staff
def dashboard(request):
    """Main dashboard showing key metrics and today's activity"""
    today = date.today()

    cache_key = f'dashboard_stats_{request.tenant.id}_{today}'
    stats = cache.get(cache_key)

    if not stats:
        total_rooms = Room.objects.count()
        available_rooms = Room.objects.filter(status=RoomStatus.AVAILABLE).count()
        occupied_rooms = Room.objects.filter(status=RoomStatus.OCCUPIED).count()

        todays_checkins = Reservation.objects.filter(
            check_in_date=today,
            status__in=[ReservationStatus.CONFIRMED, ReservationStatus.CHECKED_IN]
        ).count()

        todays_checkouts = Reservation.objects.filter(
            check_out_date=today,
            status=ReservationStatus.CHECKED_IN
        ).count()

        active_reservations = Reservation.objects.filter(
            status__in=[ReservationStatus.CONFIRMED, ReservationStatus.CHECKED_IN]
        ).count()

        # Housekeeping stats
        pending_tasks = HousekeepingTask.objects.filter(status=TaskStatus.PENDING).count()
        in_progress_tasks = HousekeepingTask.objects.filter(status=TaskStatus.IN_PROGRESS).count()
        completed_today_tasks = HousekeepingTask.objects.filter(
            status=TaskStatus.COMPLETED,
            completed_at__date=today
        ).count()

        # Financial stats
        from django.db.models import Sum
        todays_payments = Payment.objects.filter(
            created_at__date=today,
            status=PaymentStatus.COMPLETED
        ).aggregate(total=Sum('amount'))['total'] or 0

        pending_payments = Reservation.objects.filter(
            status__in=[ReservationStatus.CONFIRMED, ReservationStatus.CHECKED_IN]
        ).aggregate(total=Sum('total_amount'))['total'] or 0

        paid_payments = Reservation.objects.filter(
            status__in=[ReservationStatus.CONFIRMED, ReservationStatus.CHECKED_IN]
        ).aggregate(total=Sum('paid_amount'))['total'] or 0

        outstanding_balance = pending_payments - paid_payments

        stats = {
            'total_rooms': total_rooms,
            'available_rooms': available_rooms,
            'occupied_rooms': occupied_rooms,
            'occupancy_rate': (occupied_rooms / total_rooms * 100) if total_rooms > 0 else 0,
            'todays_checkins': todays_checkins,
            'todays_checkouts': todays_checkouts,
            'active_reservations': active_reservations,
            'pending_tasks': pending_tasks,
            'in_progress_tasks': in_progress_tasks,
            'completed_today_tasks': completed_today_tasks,
            'todays_payments': todays_payments,
            'outstanding_balance': outstanding_balance,
        }
        cache.set(cache_key, stats, 300)

    upcoming_checkins = Reservation.objects.filter(
        check_in_date=today,
        status=ReservationStatus.CONFIRMED
    ).select_related('room')[:10]

    pending_checkouts = Reservation.objects.filter(
        check_out_date=today,
        status=ReservationStatus.CHECKED_IN
    ).select_related('room')[:10]

    # Get pending housekeeping tasks
    urgent_tasks = HousekeepingTask.objects.filter(
        status__in=[TaskStatus.PENDING, TaskStatus.IN_PROGRESS],
        priority__in=[TaskPriority.URGENT, TaskPriority.HIGH]
    ).select_related('room', 'assigned_to').order_by('-priority', 'scheduled_for')[:5]

    # Get recent payments
    recent_payments = Payment.objects.filter(
        status=PaymentStatus.COMPLETED
    ).select_related('reservation', 'processed_by').order_by('-created_at')[:5]

    context = {
        'stats': stats,
        'upcoming_checkins': upcoming_checkins,
        'pending_checkouts': pending_checkouts,
        'urgent_tasks': urgent_tasks,
        'recent_payments': recent_payments,
        'tenant': request.tenant,
        'user_profile': request.user_profile,
    }

    return render(request, 'hotels/dashboard.html', context)


@any_staff
def room_list(request):
    """List all rooms with filtering and search"""
    rooms = Room.objects.select_related('tenant').prefetch_related('reservations')

    status_filter = request.GET.get('status')
    room_type_filter = request.GET.get('room_type')
    search = request.GET.get('search')

    if status_filter:
        rooms = rooms.filter(status=status_filter)
    if room_type_filter:
        rooms = rooms.filter(room_type=room_type_filter)
    if search:
        rooms = rooms.filter(
            Q(room_number__icontains=search) |
            Q(description__icontains=search)
        )

    rooms = rooms.order_by('floor', 'room_number')

    template = 'hotels/partials/room_list.html' if request.htmx else 'hotels/room_list.html'
    return render(request, template, {'rooms': rooms})


@any_staff
def room_detail(request, room_id):
    """Show room details and upcoming reservations"""
    room = get_object_or_404(Room.objects.select_related('tenant'), id=room_id)

    upcoming_reservations = room.reservations.filter(
        check_out_date__gte=date.today(),
        status__in=[ReservationStatus.CONFIRMED, ReservationStatus.CHECKED_IN]
    ).order_by('check_in_date')[:5]

    context = {
        'room': room,
        'upcoming_reservations': upcoming_reservations,
    }

    template = 'hotels/partials/room_detail.html' if request.htmx else 'hotels/room_detail.html'
    return render(request, template, context)


@require_http_methods(["POST"])
@any_staff
def room_update_status(request, room_id):
    """Update room status (HTMX endpoint)"""
    room = get_object_or_404(Room, id=room_id)
    new_status = request.POST.get('status')

    if new_status in dict(RoomStatus.choices):
        room.status = new_status
        room.save()

        cache_key = f'dashboard_stats_{request.tenant.id}_{date.today()}'
        cache.delete(cache_key)

        messages.success(request, f'Room {room.room_number} status updated to {room.get_status_display()}')

    return render(request, 'hotels/partials/room_card.html', {'room': room})


@any_staff
def reservation_list(request):
    """List all reservations with filtering"""
    reservations = Reservation.objects.select_related('room', 'tenant', 'created_by')

    status_filter = request.GET.get('status')
    date_filter = request.GET.get('date_filter')
    search = request.GET.get('search')

    if status_filter:
        reservations = reservations.filter(status=status_filter)

    if date_filter == 'today':
        reservations = reservations.filter(check_in_date=date.today())
    elif date_filter == 'upcoming':
        reservations = reservations.filter(check_in_date__gte=date.today())
    elif date_filter == 'past':
        reservations = reservations.filter(check_out_date__lt=date.today())

    if search:
        reservations = reservations.filter(
            Q(guest_name__icontains=search) |
            Q(guest_email__icontains=search) |
            Q(guest_phone__icontains=search) |
            Q(room__room_number__icontains=search)
        )

    reservations = reservations.order_by('-check_in_date', '-created_at')[:50]

    template = 'hotels/partials/reservation_list.html' if request.htmx else 'hotels/reservation_list.html'
    return render(request, template, {'reservations': reservations})


@any_staff
def reservation_detail(request, reservation_id):
    """Show reservation details"""
    reservation = get_object_or_404(
        Reservation.objects.select_related('room', 'tenant', 'created_by'),
        id=reservation_id
    )

    context = {'reservation': reservation}

    template = 'hotels/partials/reservation_detail.html' if request.htmx else 'hotels/reservation_detail.html'
    return render(request, template, context)


@front_desk_or_higher
def reservation_create(request):
    """Create a new reservation"""
    if request.method == 'POST':
        try:
            room_id = request.POST.get('room_id')
            room = Room.objects.get(id=room_id)

            check_in_date = request.POST.get('check_in_date')
            check_out_date = request.POST.get('check_out_date')
            number_of_guests = int(request.POST.get('number_of_guests', 1))

            check_in = date.fromisoformat(check_in_date)
            check_out = date.fromisoformat(check_out_date)
            nights = (check_out - check_in).days

            total_amount = room.price_per_night * Decimal(nights)

            reservation = Reservation(
                tenant=request.tenant,
                room=room,
                guest_name=request.POST.get('guest_name'),
                guest_email=request.POST.get('guest_email'),
                guest_phone=request.POST.get('guest_phone'),
                guest_id_number=request.POST.get('guest_id_number', ''),
                check_in_date=check_in,
                check_out_date=check_out,
                number_of_guests=number_of_guests,
                total_amount=total_amount,
                special_requests=request.POST.get('special_requests', ''),
                status=ReservationStatus.CONFIRMED,
                created_by=request.user if request.user.is_authenticated else None,
            )
            reservation.save()

            room.status = RoomStatus.RESERVED
            room.save()

            cache_key = f'dashboard_stats_{request.tenant.id}_{date.today()}'
            cache.delete(cache_key)

            send_reservation_notification.delay(reservation.id)

            messages.success(request, f'Reservation created for {reservation.guest_name}')

            if request.htmx:
                return render(request, 'hotels/partials/reservation_detail.html', {'reservation': reservation})

            return redirect('reservation_detail', reservation_id=reservation.id)

        except Exception as e:
            messages.error(request, f'Error creating reservation: {str(e)}')

    available_rooms = Room.objects.filter(
        status__in=[RoomStatus.AVAILABLE, RoomStatus.RESERVED],
        is_active=True
    ).order_by('floor', 'room_number')

    context = {'rooms': available_rooms}
    template = 'hotels/partials/reservation_form.html' if request.htmx else 'hotels/reservation_create.html'
    return render(request, template, context)


@require_http_methods(["POST"])
@front_desk_or_higher
def reservation_checkin(request, reservation_id):
    """Check in a guest"""
    reservation = get_object_or_404(Reservation, id=reservation_id)

    if not reservation.can_check_in():
        messages.error(request, 'Cannot check in this reservation')
        return render(request, 'hotels/partials/reservation_detail.html', {'reservation': reservation})

    reservation.status = ReservationStatus.CHECKED_IN
    reservation.actual_check_in = timezone.now()
    reservation.save()

    reservation.room.status = RoomStatus.OCCUPIED
    reservation.room.save()

    cache_key = f'dashboard_stats_{request.tenant.id}_{date.today()}'
    cache.delete(cache_key)

    messages.success(request, f'Guest {reservation.guest_name} checked in successfully')

    return render(request, 'hotels/partials/reservation_detail.html', {'reservation': reservation})


@require_http_methods(["POST"])
@front_desk_or_higher
def reservation_checkout(request, reservation_id):
    """Check out a guest"""
    reservation = get_object_or_404(Reservation, id=reservation_id)

    if not reservation.can_check_out():
        messages.error(request, 'Cannot check out this reservation')
        return render(request, 'hotels/partials/reservation_detail.html', {'reservation': reservation})

    reservation.status = ReservationStatus.CHECKED_OUT
    reservation.actual_check_out = timezone.now()
    reservation.save()

    reservation.room.status = RoomStatus.CLEANING
    reservation.room.save()

    # Auto-create cleaning task
    HousekeepingTask.objects.create(
        tenant=request.tenant,
        room=reservation.room,
        task_type=TaskType.CLEANING,
        priority=TaskPriority.HIGH,
        status=TaskStatus.PENDING,
        description=f'Room cleaning after checkout - Guest: {reservation.guest_name}',
        assigned_by=request.user,
        scheduled_for=timezone.now(),
        estimated_duration=30
    )

    cache_key = f'dashboard_stats_{request.tenant.id}_{date.today()}'
    cache.delete(cache_key)

    messages.success(request, f'Guest {reservation.guest_name} checked out successfully. Cleaning task created.')

    return render(request, 'hotels/partials/reservation_detail.html', {'reservation': reservation})


@require_http_methods(["POST"])
@front_desk_or_higher
def reservation_cancel(request, reservation_id):
    """Cancel a reservation"""
    reservation = get_object_or_404(Reservation, id=reservation_id)

    if reservation.status in [ReservationStatus.CHECKED_OUT, ReservationStatus.CANCELLED]:
        messages.error(request, 'Cannot cancel this reservation')
        return render(request, 'hotels/partials/reservation_detail.html', {'reservation': reservation})

    reservation.status = ReservationStatus.CANCELLED
    reservation.save()

    if reservation.room.status == RoomStatus.RESERVED:
        reservation.room.status = RoomStatus.AVAILABLE
        reservation.room.save()

    cache_key = f'dashboard_stats_{request.tenant.id}_{date.today()}'
    cache.delete(cache_key)

    messages.success(request, f'Reservation for {reservation.guest_name} cancelled')

    return render(request, 'hotels/partials/reservation_detail.html', {'reservation': reservation})


@require_http_methods(["POST"])
@front_desk_or_higher
def check_room_availability(request):
    """Real-time availability check via HTMX"""
    try:
        room_id = request.POST.get('room_id')
        check_in_str = request.POST.get('check_in_date')
        check_out_str = request.POST.get('check_out_date')

        # Validate inputs
        if not all([room_id, check_in_str, check_out_str]):
            return HttpResponse('')  # Return empty if incomplete

        room = get_object_or_404(Room, id=room_id)
        check_in = date.fromisoformat(check_in_str)
        check_out = date.fromisoformat(check_out_str)

        # Check if dates are valid
        if check_in >= check_out:
            return HttpResponse(
                '<div class="alert alert-warning"><i class="fas fa-exclamation-circle"></i><span>Check-out date must be after check-in date.</span></div>'
            )

        # Check availability
        available = Reservation.check_availability(room, check_in, check_out)

        # Get conflicting reservations for display
        conflicts = []
        if not available:
            conflicts = Reservation.objects.filter(
                room=room,
                status__in=[
                    ReservationStatus.CONFIRMED,
                    ReservationStatus.CHECKED_IN,
                    ReservationStatus.PENDING
                ]
            ).filter(
                Q(check_in_date__lt=check_out, check_out_date__gt=check_in)
            ).select_related('room')

        return render(request, 'hotels/partials/availability_status.html', {
            'room': room,
            'available': available,
            'conflicts': conflicts,
        })

    except Exception as e:
        return HttpResponse(
            f'<div class="alert alert-error"><i class="fas fa-exclamation-triangle"></i><span>Error checking availability: {str(e)}</span></div>'
        )


@front_desk_or_higher
def checkin_wizard(request, reservation_id):
    """Multi-step check-in wizard"""
    reservation = get_object_or_404(Reservation, id=reservation_id)
    step = int(request.GET.get('step', 1))

    if request.method == 'POST':
        if step == 2:
            # Moving from step 1 to step 2 - just advance
            return redirect(f"{request.path}?step=2")
        elif step == 3:
            # Complete check-in
            if reservation.can_check_in():
                reservation.status = ReservationStatus.CHECKED_IN
                reservation.actual_check_in = timezone.now()
                reservation.save()

                reservation.room.status = RoomStatus.OCCUPIED
                reservation.room.save()

                # Clear cache
                cache_key = f'dashboard_stats_{request.tenant.id}_{date.today()}'
                cache.delete(cache_key)

                # Log audit
                log_audit(
                    request,
                    AuditAction.CHECK_IN,
                    'reservation',
                    reservation.id,
                    f'Reservation {reservation.id} - {reservation.guest_name}',
                    {'status': 'CHECKED_IN', 'room': reservation.room.room_number}
                )

                messages.success(request, f'Guest {reservation.guest_name} checked in successfully!')
                return redirect(f"{request.path}?step=3")
            else:
                messages.error(request, 'Cannot check in this reservation')
                return redirect('reservation_detail', reservation_id=reservation.id)

    return render(request, 'hotels/checkin_wizard.html', {
        'reservation': reservation,
        'step': step,
    })


@front_desk_or_higher
def checkout_wizard(request, reservation_id):
    """Multi-step checkout wizard"""
    reservation = get_object_or_404(Reservation, id=reservation_id)
    step = int(request.GET.get('step', 1))

    if request.method == 'POST':
        if step == 2:
            # Generate invoice if needed
            if not hasattr(reservation, 'invoice'):
                invoice_number = generate_invoice_number(request.tenant)
                invoice = Invoice.objects.create(
                    tenant=request.tenant,
                    reservation=reservation,
                    invoice_number=invoice_number,
                    status=InvoiceStatus.ISSUED,
                    room_charges=reservation.total_amount,
                    tax_amount=Decimal('0.00'),
                    discount_amount=Decimal('0.00'),
                    total_amount=reservation.total_amount,
                    issued_at=timezone.now(),
                    issued_by=request.user
                )
                log_audit(
                    request,
                    AuditAction.CREATE,
                    'invoice',
                    invoice.id,
                    invoice.invoice_number,
                    {'reservation_id': reservation.id}
                )

            return redirect(f"{request.path}?step=2")

        elif step == 3:
            # Complete checkout
            if reservation.can_check_out():
                reservation.status = ReservationStatus.CHECKED_OUT
                reservation.actual_check_out = timezone.now()
                reservation.save()

                reservation.room.status = RoomStatus.CLEANING
                reservation.room.save()

                # Auto-create cleaning task
                HousekeepingTask.objects.create(
                    tenant=request.tenant,
                    room=reservation.room,
                    task_type=TaskType.CLEANING,
                    priority=TaskPriority.HIGH,
                    status=TaskStatus.PENDING,
                    description=f'Room cleaning after checkout - Guest: {reservation.guest_name}',
                    assigned_by=request.user,
                    scheduled_for=timezone.now(),
                    estimated_duration=30
                )

                # Mark invoice as paid if balance is 0
                if reservation.balance_due == 0 and hasattr(reservation, 'invoice'):
                    reservation.invoice.status = InvoiceStatus.PAID
                    reservation.invoice.save()

                # Clear cache
                cache_key = f'dashboard_stats_{request.tenant.id}_{date.today()}'
                cache.delete(cache_key)

                # Log audit
                log_audit(
                    request,
                    AuditAction.CHECK_OUT,
                    'reservation',
                    reservation.id,
                    f'Reservation {reservation.id} - {reservation.guest_name}',
                    {'status': 'CHECKED_OUT', 'room': reservation.room.room_number}
                )

                messages.success(request, f'Guest {reservation.guest_name} checked out successfully!')
                return redirect(f"{request.path}?step=3")
            else:
                messages.error(request, 'Cannot check out this reservation')
                return redirect('reservation_detail', reservation_id=reservation.id)

    return render(request, 'hotels/checkout_wizard.html', {
        'reservation': reservation,
        'step': step,
    })


# ============================================================================
# PAYMENT PROCESSING
# ============================================================================

@front_desk_or_higher
def process_payment(request, reservation_id):
    """Process a payment for a reservation"""
    reservation = get_object_or_404(Reservation, id=reservation_id)

    if request.method == 'POST':
        try:
            amount = Decimal(request.POST.get('amount', 0))
            payment_method = request.POST.get('payment_method')
            payment_type = request.POST.get('payment_type', PaymentType.PARTIAL_PAYMENT)
            reference_number = request.POST.get('reference_number', '')
            notes = request.POST.get('notes', '')

            # Validate amount
            if amount <= 0:
                messages.error(request, 'Payment amount must be greater than zero')
                return redirect('reservation_detail', reservation_id=reservation.id)

            if amount > reservation.balance_due:
                messages.error(request, f'Payment amount cannot exceed balance due (${reservation.balance_due})')
                return redirect('reservation_detail', reservation_id=reservation.id)

            # Create payment
            payment = Payment.objects.create(
                tenant=request.tenant,
                reservation=reservation,
                amount=amount,
                payment_method=payment_method,
                payment_type=payment_type,
                status=PaymentStatus.COMPLETED,
                reference_number=reference_number,
                notes=notes,
                processed_by=request.user,
                processed_at=timezone.now()
            )

            # Log audit
            log_audit(
                request,
                AuditAction.PAYMENT,
                'payment',
                payment.id,
                str(payment),
                {'amount': float(amount), 'method': payment_method, 'reservation': reservation.id}
            )

            messages.success(request, f'Payment of ${amount} processed successfully')

            # If fully paid, update invoice status if exists
            if reservation.balance_due == 0 and hasattr(reservation, 'invoice'):
                reservation.invoice.status = InvoiceStatus.PAID
                reservation.invoice.save()

            return redirect('reservation_detail', reservation_id=reservation.id)

        except Exception as e:
            messages.error(request, f'Error processing payment: {str(e)}')
            return redirect('reservation_detail', reservation_id=reservation.id)

    context = {
        'reservation': reservation,
        'payment_methods': PaymentMethod.choices,
    }

    template = 'hotels/partials/payment_form.html' if request.htmx else 'hotels/payment_form.html'
    return render(request, template, context)


@manager_or_admin
def process_refund(request, payment_id):
    """Process a refund for a payment"""
    payment = get_object_or_404(Payment, id=payment_id)

    if request.method == 'POST':
        try:
            refund_reason = request.POST.get('refund_reason', '')

            if not refund_reason:
                messages.error(request, 'Refund reason is required')
                return redirect('reservation_detail', reservation_id=payment.reservation.id)

            # Create refund payment
            refund = Payment.objects.create(
                tenant=request.tenant,
                reservation=payment.reservation,
                amount=payment.amount,
                payment_method=payment.payment_method,
                payment_type=PaymentType.REFUND,
                status=PaymentStatus.COMPLETED,
                notes=f'Refund for payment #{payment.id}',
                refund_reason=refund_reason,
                processed_by=request.user,
                processed_at=timezone.now(),
                refunded_by=request.user,
                refunded_at=timezone.now()
            )

            # Update original payment
            payment.status = PaymentStatus.REFUNDED
            payment.refunded_by = request.user
            payment.refunded_at = timezone.now()
            payment.refund_reason = refund_reason
            payment.save()

            # Log audit
            log_audit(
                request,
                AuditAction.REFUND,
                'payment',
                refund.id,
                str(refund),
                {'original_payment': payment.id, 'amount': float(payment.amount), 'reason': refund_reason}
            )

            messages.success(request, f'Refund of ${payment.amount} processed successfully')
            return redirect('reservation_detail', reservation_id=payment.reservation.id)

        except Exception as e:
            messages.error(request, f'Error processing refund: {str(e)}')
            return redirect('reservation_detail', reservation_id=payment.reservation.id)

    context = {'payment': payment}
    return render(request, 'hotels/partials/refund_form.html', context)


@any_staff
def payment_list(request):
    """List all payments with filtering"""
    payments = Payment.objects.select_related('reservation', 'reservation__room', 'processed_by')

    # Filters
    status_filter = request.GET.get('status')
    payment_type_filter = request.GET.get('payment_type')
    date_from = request.GET.get('date_from')
    date_to = request.GET.get('date_to')
    search = request.GET.get('search')

    if status_filter:
        payments = payments.filter(status=status_filter)
    if payment_type_filter:
        payments = payments.filter(payment_type=payment_type_filter)
    if date_from:
        payments = payments.filter(created_at__gte=date_from)
    if date_to:
        payments = payments.filter(created_at__lte=date_to)
    if search:
        payments = payments.filter(
            Q(reservation__guest_name__icontains=search) |
            Q(reference_number__icontains=search) |
            Q(transaction_id__icontains=search)
        )

    # Calculate totals BEFORE slicing
    from django.db.models import Sum
    total_received = payments.filter(
        payment_type__in=[PaymentType.DEPOSIT, PaymentType.FULL_PAYMENT, PaymentType.PARTIAL_PAYMENT],
        status=PaymentStatus.COMPLETED
    ).aggregate(Sum('amount'))['amount__sum'] or 0

    total_refunded = payments.filter(
        payment_type=PaymentType.REFUND,
        status=PaymentStatus.COMPLETED
    ).aggregate(Sum('amount'))['amount__sum'] or 0

    # Apply ordering and limit AFTER calculating totals
    payments = payments.order_by('-created_at')[:100]

    context = {
        'payments': payments,
        'total_received': total_received,
        'total_refunded': total_refunded,
        'net_total': total_received - total_refunded,
    }

    template = 'hotels/partials/payment_list.html' if request.htmx else 'hotels/payment_list.html'
    return render(request, template, context)


# ============================================================================
# INVOICE GENERATION
# ============================================================================

@front_desk_or_higher
def generate_invoice(request, reservation_id):
    """Generate an invoice for a reservation"""
    reservation = get_object_or_404(Reservation, id=reservation_id)

    # Check if invoice already exists
    if hasattr(reservation, 'invoice'):
        messages.info(request, 'Invoice already exists for this reservation')
        return redirect('invoice_detail', invoice_id=reservation.invoice.id)

    try:
        # Generate invoice number
        invoice_number = generate_invoice_number(request.tenant)

        # Calculate amounts
        room_charges = reservation.total_amount
        tax_amount = Decimal('0.00')  # Can be configured per tenant
        discount_amount = Decimal('0.00')
        total_amount = room_charges + tax_amount - discount_amount

        # Create invoice
        invoice = Invoice.objects.create(
            tenant=request.tenant,
            reservation=reservation,
            invoice_number=invoice_number,
            status=InvoiceStatus.ISSUED if reservation.paid_amount >= reservation.total_amount else InvoiceStatus.DRAFT,
            room_charges=room_charges,
            tax_amount=tax_amount,
            discount_amount=discount_amount,
            total_amount=total_amount,
            issued_by=request.user,
            issued_at=timezone.now()
        )

        messages.success(request, f'Invoice {invoice_number} generated successfully')
        return redirect('invoice_detail', invoice_id=invoice.id)

    except Exception as e:
        messages.error(request, f'Error generating invoice: {str(e)}')
        return redirect('reservation_detail', reservation_id=reservation.id)


@any_staff
def invoice_detail(request, invoice_id):
    """Show invoice details"""
    invoice = get_object_or_404(
        Invoice.objects.select_related('reservation', 'reservation__room', 'issued_by'),
        id=invoice_id
    )

    context = {'invoice': invoice}
    template = 'hotels/partials/invoice_detail.html' if request.htmx else 'hotels/invoice_detail.html'
    return render(request, template, context)


@any_staff
def invoice_list(request):
    """List all invoices"""
    invoices = Invoice.objects.select_related('reservation', 'reservation__room', 'issued_by')

    # Filters
    status_filter = request.GET.get('status')
    search = request.GET.get('search')

    if status_filter:
        invoices = invoices.filter(status=status_filter)
    if search:
        invoices = invoices.filter(
            Q(invoice_number__icontains=search) |
            Q(reservation__guest_name__icontains=search)
        )

    invoices = invoices.order_by('-created_at')[:50]

    context = {'invoices': invoices}
    template = 'hotels/partials/invoice_list.html' if request.htmx else 'hotels/invoice_list.html'
    return render(request, template, context)


# ============================================================================
# HOUSEKEEPING MANAGEMENT
# ============================================================================

@manager_or_admin
def housekeeping_dashboard(request):
    """Housekeeping management dashboard for managers"""
    today = date.today()

    # Get task statistics
    pending_tasks = HousekeepingTask.objects.filter(status=TaskStatus.PENDING).count()
    in_progress_tasks = HousekeepingTask.objects.filter(status=TaskStatus.IN_PROGRESS).count()
    completed_today = HousekeepingTask.objects.filter(
        status=TaskStatus.COMPLETED,
        completed_at__date=today
    ).count()

    # Get all tasks
    tasks = HousekeepingTask.objects.select_related(
        'room', 'assigned_to', 'assigned_by'
    ).order_by('-priority', 'scheduled_for')[:50]

    # Get housekeeping staff
    from .models import UserProfile, UserRole
    housekeeping_staff = UserProfile.objects.filter(
        tenant=request.tenant,
        role=UserRole.HOUSEKEEPING,
        is_active=True
    ).select_related('user')

    context = {
        'pending_tasks': pending_tasks,
        'in_progress_tasks': in_progress_tasks,
        'completed_today': completed_today,
        'tasks': tasks,
        'housekeeping_staff': housekeeping_staff,
    }

    return render(request, 'hotels/housekeeping_dashboard.html', context)


@housekeeping_access
def my_tasks(request):
    """Personal task list for housekeeping staff"""
    today = date.today()

    # Get tasks assigned to current user
    my_pending_tasks = HousekeepingTask.objects.filter(
        assigned_to=request.user,
        status__in=[TaskStatus.PENDING, TaskStatus.IN_PROGRESS]
    ).select_related('room').order_by('-priority', 'scheduled_for')

    my_completed_today = HousekeepingTask.objects.filter(
        assigned_to=request.user,
        status=TaskStatus.COMPLETED,
        completed_at__date=today
    ).select_related('room')

    context = {
        'my_pending_tasks': my_pending_tasks,
        'my_completed_today': my_completed_today,
    }

    template = 'hotels/partials/my_tasks.html' if request.htmx else 'hotels/my_tasks.html'
    return render(request, template, context)


@manager_or_admin
def task_create(request):
    """Create a new housekeeping task"""
    if request.method == 'POST':
        try:
            room_id = request.POST.get('room_id')
            task_type = request.POST.get('task_type')
            priority = request.POST.get('priority', TaskPriority.MEDIUM)
            description = request.POST.get('description', '')
            assigned_to_id = request.POST.get('assigned_to')
            scheduled_for = request.POST.get('scheduled_for')
            estimated_duration = int(request.POST.get('estimated_duration', 30))

            room = Room.objects.get(id=room_id)

            task = HousekeepingTask.objects.create(
                tenant=request.tenant,
                room=room,
                task_type=task_type,
                priority=priority,
                description=description,
                assigned_by=request.user,
                scheduled_for=scheduled_for if scheduled_for else timezone.now(),
                estimated_duration=estimated_duration
            )

            if assigned_to_id:
                from django.contrib.auth.models import User
                assigned_to = User.objects.get(id=assigned_to_id)
                task.assigned_to = assigned_to
                task.save()

            messages.success(request, 'Housekeeping task created successfully')
            return redirect('housekeeping_dashboard')

        except Exception as e:
            messages.error(request, f'Error creating task: {str(e)}')
            return redirect('housekeeping_dashboard')

    # Get available rooms and staff
    rooms = Room.objects.filter(is_active=True).order_by('floor', 'room_number')
    from .models import UserProfile, UserRole
    housekeeping_staff = UserProfile.objects.filter(
        tenant=request.tenant,
        role=UserRole.HOUSEKEEPING,
        is_active=True
    ).select_related('user')

    context = {
        'rooms': rooms,
        'housekeeping_staff': housekeeping_staff,
        'task_types': TaskType.choices,
        'priorities': TaskPriority.choices,
    }

    return render(request, 'hotels/task_create.html', context)


@require_http_methods(["POST"])
@housekeeping_access
def task_start(request, task_id):
    """Start a housekeeping task"""
    task = get_object_or_404(HousekeepingTask, id=task_id)

    if task.status != TaskStatus.PENDING:
        messages.error(request, 'Task has already been started or completed')
        return redirect('my_tasks')

    task.status = TaskStatus.IN_PROGRESS
    task.started_at = timezone.now()
    task.save()

    messages.success(request, f'Started task for Room {task.room.room_number}')
    return redirect('my_tasks')


@require_http_methods(["POST"])
@housekeeping_access
def task_complete(request, task_id):
    """Complete a housekeeping task"""
    task = get_object_or_404(HousekeepingTask, id=task_id)

    if task.status == TaskStatus.COMPLETED:
        messages.error(request, 'Task is already completed')
        return redirect('my_tasks')

    notes = request.POST.get('notes', '')

    task.status = TaskStatus.COMPLETED
    task.completed_at = timezone.now()
    if notes:
        task.notes = f"{task.notes}\n{notes}" if task.notes else notes
    task.save()

    # Update room status if cleaning task
    if task.task_type == TaskType.CLEANING:
        task.room.status = RoomStatus.AVAILABLE
        task.room.save()

    messages.success(request, f'Task for Room {task.room.room_number} completed')
    return redirect('my_tasks')


@require_http_methods(["POST"])
@manager_or_admin
def task_assign(request, task_id):
    """Assign a task to a housekeeping staff member"""
    task = get_object_or_404(HousekeepingTask, id=task_id)

    try:
        assigned_to_id = request.POST.get('assigned_to')
        if assigned_to_id:
            from django.contrib.auth.models import User
            assigned_to = User.objects.get(id=assigned_to_id)
            task.assigned_to = assigned_to
            task.save()

            messages.success(request, f'Task assigned to {assigned_to.get_full_name() or assigned_to.username}')
        else:
            task.assigned_to = None
            task.save()
            messages.success(request, 'Task unassigned')

    except Exception as e:
        messages.error(request, f'Error assigning task: {str(e)}')

    return redirect('housekeeping_dashboard')
