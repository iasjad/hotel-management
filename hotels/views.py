from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.views.decorators.http import require_http_methods
from django.utils import timezone
from django.db.models import Q, Count
from django.core.cache import cache
from datetime import date, timedelta
from decimal import Decimal

from .models import Tenant, Room, Reservation, RoomStatus, ReservationStatus
from .tasks import send_reservation_notification
from .permissions import any_staff, front_desk_or_higher


@login_required
def select_hotel(request):
    """Allow staff to select which hotel/property they're managing"""
    if request.method == 'POST':
        tenant_id = request.POST.get('tenant_id')
        try:
            tenant = Tenant.objects.get(id=tenant_id, is_active=True)
            request.session['tenant_id'] = tenant.id
            messages.success(request, f'Now managing: {tenant.name}')
            return redirect('dashboard')
        except Tenant.DoesNotExist:
            messages.error(request, 'Invalid hotel selection')

    tenants = Tenant.objects.filter(is_active=True)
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

        stats = {
            'total_rooms': total_rooms,
            'available_rooms': available_rooms,
            'occupied_rooms': occupied_rooms,
            'occupancy_rate': (occupied_rooms / total_rooms * 100) if total_rooms > 0 else 0,
            'todays_checkins': todays_checkins,
            'todays_checkouts': todays_checkouts,
            'active_reservations': active_reservations,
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

    context = {
        'stats': stats,
        'upcoming_checkins': upcoming_checkins,
        'pending_checkouts': pending_checkouts,
        'tenant': request.tenant,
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

    cache_key = f'dashboard_stats_{request.tenant.id}_{date.today()}'
    cache.delete(cache_key)

    messages.success(request, f'Guest {reservation.guest_name} checked out successfully')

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
