import pytest
from django.test import TestClient
from django.urls import reverse
from django.contrib.auth.models import User
from datetime import date, timedelta
from decimal import Decimal

from .models import (
    Tenant, Room, Reservation,
    RoomType, RoomStatus, ReservationStatus
)
from .middleware import set_current_tenant


@pytest.fixture
def tenant():
    """Create a test tenant"""
    return Tenant.objects.create(
        name="Test Hotel",
        slug="test-hotel",
        subdomain="test",
        contact_email="test@hotel.com",
        contact_phone="1234567890",
        is_active=True
    )


@pytest.fixture
def another_tenant():
    """Create another tenant for multi-tenancy tests"""
    return Tenant.objects.create(
        name="Another Hotel",
        slug="another-hotel",
        subdomain="another",
        contact_email="another@hotel.com",
        is_active=True
    )


@pytest.fixture
def room(tenant):
    """Create a test room"""
    set_current_tenant(tenant)
    room = Room.objects.create(
        tenant=tenant,
        room_number="101",
        room_type=RoomType.DOUBLE,
        status=RoomStatus.AVAILABLE,
        floor=1,
        capacity=2,
        price_per_night=Decimal('100.00'),
        description="A nice double room",
        is_active=True
    )
    set_current_tenant(None)
    return room


@pytest.fixture
def reservation(tenant, room):
    """Create a test reservation"""
    set_current_tenant(tenant)
    tomorrow = date.today() + timedelta(days=1)
    checkout = tomorrow + timedelta(days=3)

    reservation = Reservation.objects.create(
        tenant=tenant,
        room=room,
        guest_name="John Doe",
        guest_email="john@example.com",
        guest_phone="+1234567890",
        check_in_date=tomorrow,
        check_out_date=checkout,
        number_of_guests=2,
        total_amount=Decimal('300.00'),
        status=ReservationStatus.CONFIRMED
    )
    set_current_tenant(None)
    return reservation


@pytest.fixture
def client_with_tenant(tenant):
    """Create a test client with tenant in session"""
    client = TestClient()
    session = client.session
    session['tenant_id'] = tenant.id
    session.save()
    return client


@pytest.mark.django_db
class TestTenantModel:
    """Test Tenant model"""

    def test_tenant_creation(self, tenant):
        assert tenant.name == "Test Hotel"
        assert tenant.slug == "test-hotel"
        assert tenant.is_active is True
        assert str(tenant) == "Test Hotel"

    def test_tenant_unique_slug(self, tenant):
        with pytest.raises(Exception):
            Tenant.objects.create(
                name="Duplicate",
                slug="test-hotel",
                subdomain="duplicate",
                contact_email="dup@hotel.com"
            )


@pytest.mark.django_db
class TestRoomModel:
    """Test Room model and multi-tenancy"""

    def test_room_creation(self, room, tenant):
        assert room.room_number == "101"
        assert room.tenant == tenant
        assert room.room_type == RoomType.DOUBLE
        assert room.is_available() is True

    def test_room_tenant_isolation(self, tenant, another_tenant):
        """Test that rooms are isolated by tenant"""
        set_current_tenant(tenant)
        room1 = Room.objects.create(
            tenant=tenant,
            room_number="201",
            room_type=RoomType.SINGLE,
            status=RoomStatus.AVAILABLE,
            floor=2,
            capacity=1,
            price_per_night=Decimal('80.00')
        )

        set_current_tenant(another_tenant)
        room2 = Room.objects.create(
            tenant=another_tenant,
            room_number="201",
            room_type=RoomType.SUITE,
            status=RoomStatus.AVAILABLE,
            floor=2,
            capacity=4,
            price_per_night=Decimal('200.00')
        )

        set_current_tenant(tenant)
        tenant_rooms = Room.objects.all()
        assert tenant_rooms.count() == 1
        assert room1 in tenant_rooms
        assert room2 not in tenant_rooms

        set_current_tenant(another_tenant)
        another_tenant_rooms = Room.objects.all()
        assert another_tenant_rooms.count() == 1
        assert room2 in another_tenant_rooms

        set_current_tenant(None)

    def test_room_unique_number_per_tenant(self, tenant, room):
        """Test that room numbers are unique per tenant"""
        set_current_tenant(tenant)
        with pytest.raises(Exception):
            Room.objects.create(
                tenant=tenant,
                room_number="101",
                room_type=RoomType.SINGLE,
                status=RoomStatus.AVAILABLE,
                floor=1,
                capacity=1,
                price_per_night=Decimal('90.00')
            )
        set_current_tenant(None)


@pytest.mark.django_db
class TestReservationModel:
    """Test Reservation model"""

    def test_reservation_creation(self, reservation):
        assert reservation.guest_name == "John Doe"
        assert reservation.nights == 3
        assert reservation.total_amount == Decimal('300.00')
        assert reservation.balance_due == Decimal('300.00')

    def test_reservation_validation(self, tenant, room):
        """Test reservation date validation"""
        set_current_tenant(tenant)
        today = date.today()
        yesterday = today - timedelta(days=1)

        with pytest.raises(Exception):
            Reservation.objects.create(
                tenant=tenant,
                room=room,
                guest_name="Invalid Guest",
                guest_email="invalid@example.com",
                guest_phone="+1234567890",
                check_in_date=today,
                check_out_date=yesterday,
                number_of_guests=2,
                total_amount=Decimal('100.00')
            )
        set_current_tenant(None)

    def test_reservation_capacity_validation(self, tenant, room):
        """Test that number of guests doesn't exceed room capacity"""
        set_current_tenant(tenant)
        tomorrow = date.today() + timedelta(days=1)
        checkout = tomorrow + timedelta(days=2)

        with pytest.raises(Exception):
            Reservation.objects.create(
                tenant=tenant,
                room=room,
                guest_name="Too Many Guests",
                guest_email="many@example.com",
                guest_phone="+1234567890",
                check_in_date=tomorrow,
                check_out_date=checkout,
                number_of_guests=5,
                total_amount=Decimal('200.00')
            )
        set_current_tenant(None)

    def test_reservation_can_check_in(self, reservation):
        """Test check-in eligibility"""
        assert reservation.status == ReservationStatus.CONFIRMED
        reservation.check_in_date = date.today()
        assert reservation.can_check_in() is True

        reservation.check_in_date = date.today() + timedelta(days=5)
        assert reservation.can_check_in() is False


@pytest.mark.django_db
class TestViews:
    """Test Django views"""

    def test_select_hotel_view(self, tenant):
        """Test hotel selection view"""
        client = TestClient()
        response = client.get(reverse('select_hotel'))
        assert response.status_code == 200
        assert tenant.name.encode() in response.content

    def test_select_hotel_post(self, tenant):
        """Test selecting a hotel"""
        client = TestClient()
        response = client.post(reverse('select_hotel'), {'tenant_id': tenant.id})
        assert response.status_code == 302
        assert response.url == reverse('dashboard')
        assert client.session['tenant_id'] == tenant.id

    def test_dashboard_requires_tenant(self):
        """Test that dashboard requires tenant selection"""
        client = TestClient()
        response = client.get(reverse('dashboard'))
        assert response.status_code == 302

    def test_dashboard_with_tenant(self, client_with_tenant, tenant, room):
        """Test dashboard with selected tenant"""
        response = client_with_tenant.get(reverse('dashboard'))
        assert response.status_code == 200
        assert tenant.name.encode() in response.content

    def test_room_list_view(self, client_with_tenant, room):
        """Test room list view"""
        response = client_with_tenant.get(reverse('room_list'))
        assert response.status_code == 200
        assert room.room_number.encode() in response.content

    def test_room_list_filtering(self, client_with_tenant, room):
        """Test room list filtering"""
        response = client_with_tenant.get(reverse('room_list'), {'status': 'AVAILABLE'})
        assert response.status_code == 200
        assert room.room_number.encode() in response.content

        response = client_with_tenant.get(reverse('room_list'), {'status': 'OCCUPIED'})
        assert response.status_code == 200
        assert room.room_number.encode() not in response.content

    def test_reservation_create_view(self, client_with_tenant, room):
        """Test creating a reservation"""
        tomorrow = date.today() + timedelta(days=1)
        checkout = tomorrow + timedelta(days=2)

        data = {
            'room_id': room.id,
            'guest_name': 'Jane Smith',
            'guest_email': 'jane@example.com',
            'guest_phone': '+0987654321',
            'check_in_date': tomorrow.isoformat(),
            'check_out_date': checkout.isoformat(),
            'number_of_guests': 2,
        }

        response = client_with_tenant.post(reverse('reservation_create'), data)
        assert response.status_code == 302

        set_current_tenant(room.tenant)
        reservation = Reservation.objects.filter(guest_email='jane@example.com').first()
        assert reservation is not None
        assert reservation.guest_name == 'Jane Smith'
        assert reservation.room == room
        set_current_tenant(None)

    def test_reservation_checkin(self, client_with_tenant, reservation):
        """Test checking in a guest"""
        reservation.check_in_date = date.today()
        reservation.save()

        response = client_with_tenant.post(
            reverse('reservation_checkin', args=[reservation.id])
        )
        assert response.status_code == 200

        reservation.refresh_from_db()
        assert reservation.status == ReservationStatus.CHECKED_IN
        assert reservation.actual_check_in is not None

    def test_reservation_checkout(self, client_with_tenant, reservation):
        """Test checking out a guest"""
        reservation.status = ReservationStatus.CHECKED_IN
        reservation.save()

        response = client_with_tenant.post(
            reverse('reservation_checkout', args=[reservation.id])
        )
        assert response.status_code == 200

        reservation.refresh_from_db()
        assert reservation.status == ReservationStatus.CHECKED_OUT
        assert reservation.actual_check_out is not None


@pytest.mark.django_db
class TestMiddleware:
    """Test tenant middleware"""

    def test_middleware_sets_tenant(self, tenant):
        """Test that middleware sets tenant from session"""
        client = TestClient()
        session = client.session
        session['tenant_id'] = tenant.id
        session.save()

        response = client.get(reverse('dashboard'))
        assert response.status_code == 200

    def test_middleware_redirects_without_tenant(self):
        """Test that middleware redirects when no tenant selected"""
        client = TestClient()
        response = client.get(reverse('dashboard'))
        assert response.status_code == 302
        assert 'select-hotel' in response.url


@pytest.mark.django_db
class TestCaching:
    """Test Redis caching"""

    def test_dashboard_stats_cached(self, client_with_tenant, room):
        """Test that dashboard stats are cached"""
        from django.core.cache import cache

        cache_key = f'dashboard_stats_{room.tenant.id}_{date.today()}'
        cache.delete(cache_key)

        response1 = client_with_tenant.get(reverse('dashboard'))
        assert response1.status_code == 200

        cached_stats = cache.get(cache_key)
        assert cached_stats is not None
        assert 'total_rooms' in cached_stats
        assert cached_stats['total_rooms'] == 1


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
