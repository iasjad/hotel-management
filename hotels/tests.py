import pytest
from django.test import Client
from django.urls import reverse
from django.contrib.auth.models import User
from datetime import date, timedelta
from decimal import Decimal

from .models import (
    Tenant, Room, Reservation,
    RoomType, RoomStatus, ReservationStatus,
    UserProfile, UserRole,
    Payment, PaymentMethod, PaymentStatus, PaymentType,
    Invoice, InvoiceStatus,
    HousekeepingTask, TaskType, TaskStatus, TaskPriority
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
    client = Client()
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
        client = Client()
        response = client.get(reverse('select_hotel'))
        assert response.status_code == 200
        assert tenant.name.encode() in response.content

    def test_select_hotel_post(self, tenant):
        """Test selecting a hotel"""
        client = Client()
        response = client.post(reverse('select_hotel'), {'tenant_id': tenant.id})
        assert response.status_code == 302
        assert response.url == reverse('dashboard')
        assert client.session['tenant_id'] == tenant.id

    def test_dashboard_requires_tenant(self):
        """Test that dashboard requires tenant selection"""
        client = Client()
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
        client = Client()
        session = client.session
        session['tenant_id'] = tenant.id
        session.save()

        response = client.get(reverse('dashboard'))
        assert response.status_code == 200

    def test_middleware_redirects_without_tenant(self):
        """Test that middleware redirects when no tenant selected"""
        client = Client()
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


# ============================================================================
# NEW FEATURE TESTS - Authentication, Payments, Housekeeping, Invoices
# ============================================================================

@pytest.fixture
def user():
    """Create a test user"""
    return User.objects.create_user(
        username='testuser',
        email='test@example.com',
        password='testpass123',
        first_name='Test',
        last_name='User'
    )


@pytest.fixture
def admin_user(tenant, user):
    """Create an admin user with profile"""
    set_current_tenant(tenant)
    profile = UserProfile.objects.create(
        tenant=tenant,
        user=user,
        role=UserRole.ADMIN,
        phone='+1234567890',
        is_active=True
    )
    set_current_tenant(None)
    return user


@pytest.fixture
def manager_user(tenant):
    """Create a manager user"""
    user = User.objects.create_user(username='manager', password='pass123')
    set_current_tenant(tenant)
    UserProfile.objects.create(
        tenant=tenant,
        user=user,
        role=UserRole.MANAGER,
        is_active=True
    )
    set_current_tenant(None)
    return user


@pytest.fixture
def frontdesk_user(tenant):
    """Create a front desk user"""
    user = User.objects.create_user(username='frontdesk', password='pass123')
    set_current_tenant(tenant)
    UserProfile.objects.create(
        tenant=tenant,
        user=user,
        role=UserRole.FRONT_DESK,
        is_active=True
    )
    set_current_tenant(None)
    return user


@pytest.fixture
def housekeeping_user(tenant):
    """Create a housekeeping user"""
    user = User.objects.create_user(username='housekeeper', password='pass123')
    set_current_tenant(tenant)
    UserProfile.objects.create(
        tenant=tenant,
        user=user,
        role=UserRole.HOUSEKEEPING,
        is_active=True
    )
    set_current_tenant(None)
    return user


@pytest.fixture
def payment(tenant, reservation, user):
    """Create a test payment"""
    set_current_tenant(tenant)
    payment = Payment.objects.create(
        tenant=tenant,
        reservation=reservation,
        amount=Decimal('150.00'),
        payment_method=PaymentMethod.CREDIT_CARD,
        payment_type=PaymentType.DEPOSIT,
        status=PaymentStatus.COMPLETED,
        processed_by=user
    )
    set_current_tenant(None)
    return payment


@pytest.fixture
def invoice(tenant, reservation):
    """Create a test invoice"""
    set_current_tenant(tenant)
    invoice = Invoice.objects.create(
        tenant=tenant,
        reservation=reservation,
        invoice_number='INV-001',
        status=InvoiceStatus.DRAFT,
        room_charges=Decimal('300.00'),
        tax_amount=Decimal('30.00'),
        discount_amount=Decimal('0.00'),
        total_amount=Decimal('330.00')
    )
    set_current_tenant(None)
    return invoice


@pytest.fixture
def housekeeping_task(tenant, room, housekeeping_user):
    """Create a test housekeeping task"""
    set_current_tenant(tenant)
    task = HousekeepingTask.objects.create(
        tenant=tenant,
        room=room,
        task_type=TaskType.CLEANING,
        priority=TaskPriority.NORMAL,
        status=TaskStatus.PENDING,
        assigned_to=housekeeping_user,
        description='Clean room after checkout'
    )
    set_current_tenant(None)
    return task


@pytest.mark.django_db
class TestUserProfile:
    """Test UserProfile model and authentication"""

    def test_user_profile_creation(self, admin_user, tenant):
        """Test creating a user profile"""
        set_current_tenant(tenant)
        profile = UserProfile.objects.get(user=admin_user)
        assert profile.role == UserRole.ADMIN
        assert profile.tenant == tenant
        assert profile.is_active is True
        set_current_tenant(None)

    def test_user_can_have_multiple_tenants(self, tenant, another_tenant, user):
        """Test that a user can have profiles in multiple tenants"""
        set_current_tenant(tenant)
        profile1 = UserProfile.objects.create(
            tenant=tenant,
            user=user,
            role=UserRole.MANAGER
        )
        set_current_tenant(None)

        set_current_tenant(another_tenant)
        profile2 = UserProfile.objects.create(
            tenant=another_tenant,
            user=user,
            role=UserRole.FRONT_DESK
        )
        set_current_tenant(None)

        assert profile1.tenant != profile2.tenant
        assert profile1.user == profile2.user

    def test_unique_user_per_tenant(self, tenant, admin_user):
        """Test that user-tenant combination is unique"""
        set_current_tenant(tenant)
        with pytest.raises(Exception):
            UserProfile.objects.create(
                tenant=tenant,
                user=admin_user,
                role=UserRole.MANAGER
            )
        set_current_tenant(None)


@pytest.mark.django_db
class TestPaymentModel:
    """Test Payment model"""

    def test_payment_creation(self, payment, reservation):
        """Test creating a payment"""
        assert payment.amount == Decimal('150.00')
        assert payment.reservation == reservation
        assert payment.status == PaymentStatus.COMPLETED
        assert payment.payment_type == PaymentType.DEPOSIT

    def test_payment_updates_reservation_paid_amount(self, tenant, reservation, user):
        """Test that completed payments update reservation paid_amount"""
        set_current_tenant(tenant)
        initial_paid = reservation.paid_amount

        payment = Payment.objects.create(
            tenant=tenant,
            reservation=reservation,
            amount=Decimal('100.00'),
            payment_method=PaymentMethod.CASH,
            payment_type=PaymentType.PARTIAL_PAYMENT,
            status=PaymentStatus.COMPLETED,
            processed_by=user
        )

        reservation.refresh_from_db()
        assert reservation.paid_amount == initial_paid + Decimal('100.00')
        set_current_tenant(None)

    def test_refund_reduces_paid_amount(self, tenant, reservation, user):
        """Test that refunds reduce paid amount"""
        set_current_tenant(tenant)

        # Make initial payment
        Payment.objects.create(
            tenant=tenant,
            reservation=reservation,
            amount=Decimal('200.00'),
            payment_method=PaymentMethod.CASH,
            payment_type=PaymentType.DEPOSIT,
            status=PaymentStatus.COMPLETED,
            processed_by=user
        )
        reservation.refresh_from_db()
        paid_after_payment = reservation.paid_amount

        # Process refund
        Payment.objects.create(
            tenant=tenant,
            reservation=reservation,
            amount=Decimal('50.00'),
            payment_method=PaymentMethod.CASH,
            payment_type=PaymentType.REFUND,
            status=PaymentStatus.COMPLETED,
            processed_by=user,
            refund_reason='Customer request'
        )

        reservation.refresh_from_db()
        assert reservation.paid_amount == paid_after_payment - Decimal('50.00')
        set_current_tenant(None)

    def test_payment_tenant_isolation(self, tenant, another_tenant, user):
        """Test that payments are isolated by tenant"""
        set_current_tenant(tenant)
        room1 = Room.objects.create(
            tenant=tenant,
            room_number='301',
            room_type=RoomType.SINGLE,
            status=RoomStatus.AVAILABLE,
            floor=3,
            capacity=1,
            price_per_night=Decimal('80.00')
        )
        res1 = Reservation.objects.create(
            tenant=tenant,
            room=room1,
            guest_name='Guest 1',
            guest_email='guest1@example.com',
            check_in_date=date.today() + timedelta(days=1),
            check_out_date=date.today() + timedelta(days=3),
            number_of_guests=1,
            total_amount=Decimal('160.00')
        )
        payment1 = Payment.objects.create(
            tenant=tenant,
            reservation=res1,
            amount=Decimal('160.00'),
            payment_method=PaymentMethod.CASH,
            payment_type=PaymentType.FULL_PAYMENT,
            status=PaymentStatus.COMPLETED,
            processed_by=user
        )

        tenant_payments = Payment.objects.all()
        assert tenant_payments.count() == 1
        assert payment1 in tenant_payments
        set_current_tenant(None)


@pytest.mark.django_db
class TestInvoiceModel:
    """Test Invoice model"""

    def test_invoice_creation(self, invoice, reservation):
        """Test creating an invoice"""
        assert invoice.reservation == reservation
        assert invoice.invoice_number == 'INV-001'
        assert invoice.total_amount == Decimal('330.00')
        assert invoice.status == InvoiceStatus.DRAFT

    def test_invoice_unique_per_reservation(self, tenant, reservation):
        """Test that each reservation can only have one invoice"""
        set_current_tenant(tenant)
        Invoice.objects.create(
            tenant=tenant,
            reservation=reservation,
            invoice_number='INV-TEST-1',
            room_charges=Decimal('300.00'),
            total_amount=Decimal('300.00')
        )

        with pytest.raises(Exception):
            Invoice.objects.create(
                tenant=tenant,
                reservation=reservation,
                invoice_number='INV-TEST-2',
                room_charges=Decimal('300.00'),
                total_amount=Decimal('300.00')
            )
        set_current_tenant(None)

    def test_invoice_number_unique(self, tenant, reservation, room):
        """Test that invoice numbers are unique"""
        set_current_tenant(tenant)
        Invoice.objects.create(
            tenant=tenant,
            reservation=reservation,
            invoice_number='INV-UNIQUE',
            room_charges=Decimal('300.00'),
            total_amount=Decimal('300.00')
        )

        res2 = Reservation.objects.create(
            tenant=tenant,
            room=room,
            guest_name='Another Guest',
            guest_email='another@example.com',
            check_in_date=date.today() + timedelta(days=10),
            check_out_date=date.today() + timedelta(days=12),
            number_of_guests=1,
            total_amount=Decimal('200.00')
        )

        with pytest.raises(Exception):
            Invoice.objects.create(
                tenant=tenant,
                reservation=res2,
                invoice_number='INV-UNIQUE',
                room_charges=Decimal('200.00'),
                total_amount=Decimal('200.00')
            )
        set_current_tenant(None)


@pytest.mark.django_db
class TestHousekeepingTask:
    """Test HousekeepingTask model"""

    def test_task_creation(self, housekeeping_task, room):
        """Test creating a housekeeping task"""
        assert housekeeping_task.room == room
        assert housekeeping_task.task_type == TaskType.CLEANING
        assert housekeeping_task.status == TaskStatus.PENDING
        assert housekeeping_task.priority == TaskPriority.NORMAL

    def test_task_workflow(self, housekeeping_task):
        """Test task status workflow"""
        assert housekeeping_task.status == TaskStatus.PENDING

        housekeeping_task.status = TaskStatus.IN_PROGRESS
        housekeeping_task.save()
        assert housekeeping_task.status == TaskStatus.IN_PROGRESS

        housekeeping_task.status = TaskStatus.COMPLETED
        housekeeping_task.save()
        assert housekeeping_task.status == TaskStatus.COMPLETED

    def test_task_tenant_isolation(self, tenant, another_tenant, room, housekeeping_user):
        """Test that tasks are isolated by tenant"""
        set_current_tenant(tenant)
        task1 = HousekeepingTask.objects.create(
            tenant=tenant,
            room=room,
            task_type=TaskType.MAINTENANCE,
            priority=TaskPriority.HIGH,
            status=TaskStatus.PENDING,
            assigned_to=housekeeping_user
        )

        tenant_tasks = HousekeepingTask.objects.all()
        assert tenant_tasks.count() >= 1
        assert task1 in tenant_tasks

        set_current_tenant(another_tenant)
        another_tenant_tasks = HousekeepingTask.objects.all()
        assert task1 not in another_tenant_tasks
        set_current_tenant(None)


@pytest.mark.django_db
class TestReservationConflictDetection:
    """Test booking conflict detection"""

    def test_check_availability_no_conflict(self, tenant, room):
        """Test availability check with no conflicts"""
        set_current_tenant(tenant)
        check_in = date.today() + timedelta(days=1)
        check_out = date.today() + timedelta(days=3)

        available = Reservation.check_availability(room, check_in, check_out)
        assert available is True
        set_current_tenant(None)

    def test_check_availability_with_conflict(self, tenant, room, reservation):
        """Test availability check with existing reservation"""
        set_current_tenant(tenant)

        # Try to book during existing reservation period
        check_in = reservation.check_in_date
        check_out = reservation.check_out_date

        available = Reservation.check_availability(room, check_in, check_out)
        assert available is False
        set_current_tenant(None)

    def test_check_availability_adjacent_reservations(self, tenant, room):
        """Test that adjacent reservations (same-day checkout/checkin) are allowed"""
        set_current_tenant(tenant)

        # First reservation
        Reservation.objects.create(
            tenant=tenant,
            room=room,
            guest_name='First Guest',
            guest_email='first@example.com',
            check_in_date=date.today() + timedelta(days=1),
            check_out_date=date.today() + timedelta(days=3),
            number_of_guests=1,
            total_amount=Decimal('200.00'),
            status=ReservationStatus.CONFIRMED
        )

        # Second reservation starts on same day first one ends
        check_in = date.today() + timedelta(days=3)
        check_out = date.today() + timedelta(days=5)

        available = Reservation.check_availability(room, check_in, check_out)
        assert available is True
        set_current_tenant(None)


@pytest.mark.django_db
class TestAuthenticationViews:
    """Test authentication and permission views"""

    def test_login_view(self, tenant):
        """Test custom login view"""
        client = Client()
        response = client.get(reverse('login'))
        assert response.status_code == 200
        assert b'Jaras' in response.content
        assert tenant.name.encode() in response.content

    def test_login_with_credentials(self, tenant, admin_user):
        """Test logging in with valid credentials"""
        client = Client()
        response = client.post(reverse('login'), {
            'username': 'testuser',
            'password': 'testpass123'
        })
        assert response.status_code == 302
        assert response.url == reverse('select_hotel')

    def test_dashboard_requires_authentication(self, tenant):
        """Test that dashboard requires authentication"""
        client = Client()
        session = client.session
        session['tenant_id'] = tenant.id
        session.save()

        response = client.get(reverse('dashboard'))
        assert response.status_code == 302
        assert 'login' in response.url

    def test_dashboard_requires_profile(self, tenant, user):
        """Test that dashboard requires user to have profile for tenant"""
        client = Client()
        client.force_login(user)
        session = client.session
        session['tenant_id'] = tenant.id
        session.save()

        response = client.get(reverse('dashboard'))
        assert response.status_code == 302


@pytest.mark.django_db
class TestPaymentViews:
    """Test payment-related views"""

    def test_payment_list_requires_auth(self, tenant):
        """Test that payment list requires authentication"""
        client = Client()
        session = client.session
        session['tenant_id'] = tenant.id
        session.save()

        response = client.get(reverse('payment_list'))
        assert response.status_code == 302

    def test_payment_list_with_manager(self, tenant, manager_user, payment):
        """Test payment list view for manager"""
        client = Client()
        client.force_login(manager_user)
        session = client.session
        session['tenant_id'] = tenant.id
        session.save()

        response = client.get(reverse('payment_list'))
        assert response.status_code == 200


@pytest.mark.django_db
class TestHousekeepingViews:
    """Test housekeeping views"""

    def test_housekeeping_dashboard_requires_auth(self, tenant):
        """Test that housekeeping dashboard requires authentication"""
        client = Client()
        session = client.session
        session['tenant_id'] = tenant.id
        session.save()

        response = client.get(reverse('housekeeping_dashboard'))
        assert response.status_code == 302

    def test_my_tasks_for_housekeeper(self, tenant, housekeeping_user, housekeeping_task):
        """Test my tasks view for housekeeping staff"""
        client = Client()
        client.force_login(housekeeping_user)
        session = client.session
        session['tenant_id'] = tenant.id
        session.save()

        response = client.get(reverse('my_tasks'))
        assert response.status_code == 200


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
