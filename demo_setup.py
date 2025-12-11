"""
Jaras Hotel Management System - Complete Demo Setup Script

This script creates a complete demo environment with:
- 3 hotels (tenants)
- Multiple users with different roles
- Rooms for each hotel
- Sample reservations in different states
- Payments and invoices
- Housekeeping tasks

Run this script to set up a fully functional demo environment.

Usage:
    python demo_setup.py
"""

import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from django.contrib.auth.models import User
from hotels.models import (
    Tenant, Room, Reservation,
    RoomType, RoomStatus, ReservationStatus,
    UserProfile, UserRole,
    Payment, PaymentMethod, PaymentStatus, PaymentType,
    Invoice, InvoiceStatus,
    HousekeepingTask, TaskType, TaskStatus, TaskPriority
)
from hotels.middleware import set_current_tenant
from decimal import Decimal
from datetime import date, timedelta, datetime


def print_section(title):
    """Print a formatted section header"""
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}\n")


def create_tenants():
    """Create 3 demo hotels"""
    print_section("Creating Hotels (Tenants)")

    tenants_data = [
        {
            'name': 'Grand Plaza Hotel',
            'slug': 'grand-plaza',
            'subdomain': 'grandplaza',
            'contact_email': 'info@grandplaza.com',
            'contact_phone': '+1-555-0001',
            'address': '123 Grand Avenue, New York, NY 10001',
            'description': 'Luxury hotel in the heart of Manhattan'
        },
        {
            'name': 'Seaside Resort & Spa',
            'slug': 'seaside-resort',
            'subdomain': 'seaside',
            'contact_email': 'reservations@seasideresort.com',
            'contact_phone': '+1-555-0002',
            'address': '456 Beach Road, Miami, FL 33139',
            'description': 'Beachfront resort with spa facilities'
        },
        {
            'name': 'Mountain View Lodge',
            'slug': 'mountain-view',
            'subdomain': 'mountainview',
            'contact_email': 'bookings@mountainview.com',
            'contact_phone': '+1-555-0003',
            'address': '789 Alpine Way, Aspen, CO 81611',
            'description': 'Cozy mountain lodge with ski-in access'
        }
    ]

    tenants = []
    for data in tenants_data:
        tenant, created = Tenant.objects.get_or_create(
            slug=data['slug'],
            defaults=data
        )
        tenants.append(tenant)
        status = "Created" if created else "Already exists"
        print(f"[{status}] {tenant.name}")

    print(f"\nTotal hotels: {len(tenants)}")
    return tenants


def create_users_and_profiles(tenants):
    """Create users with different roles for each tenant"""
    print_section("Creating Users & Profiles")

    # Global users (access all hotels)
    global_users = [
        {'username': 'admin', 'password': 'admin123', 'role': UserRole.ADMIN, 'first_name': 'System', 'last_name': 'Admin'},
        {'username': 'manager', 'password': 'manager123', 'role': UserRole.MANAGER, 'first_name': 'John', 'last_name': 'Manager'},
    ]

    # Tenant-specific users
    tenant_users = {
        tenants[0]: [
            {'username': 'frontdesk', 'password': 'frontdesk123', 'role': UserRole.FRONT_DESK, 'first_name': 'Alice', 'last_name': 'Reception'},
            {'username': 'housekeeper', 'password': 'housekeeper123', 'role': UserRole.HOUSEKEEPING, 'first_name': 'Maria', 'last_name': 'Cleaning'},
        ],
        tenants[1]: [
            {'username': 'frontdesk2', 'password': 'frontdesk123', 'role': UserRole.FRONT_DESK, 'first_name': 'Bob', 'last_name': 'Desk'},
            {'username': 'housekeeper2', 'password': 'housekeeper123', 'role': UserRole.HOUSEKEEPING, 'first_name': 'Carlos', 'last_name': 'Janitor'},
        ],
        tenants[2]: [
            {'username': 'frontdesk3', 'password': 'frontdesk123', 'role': UserRole.FRONT_DESK, 'first_name': 'Emma', 'last_name': 'Front'},
        ],
    }

    # Create global users with profiles in all tenants
    print("\nGlobal Users (access all hotels):")
    for user_data in global_users:
        user, created = User.objects.get_or_create(
            username=user_data['username'],
            defaults={
                'first_name': user_data['first_name'],
                'last_name': user_data['last_name'],
                'is_staff': True if user_data['role'] == UserRole.ADMIN else False,
                'is_superuser': True if user_data['role'] == UserRole.ADMIN else False
            }
        )
        if created:
            user.set_password(user_data['password'])
            user.save()

        print(f"  [{user_data['username']}] - {user_data['role']}")

        # Create profile in all tenants
        for tenant in tenants:
            set_current_tenant(tenant)
            profile, _ = UserProfile.objects.get_or_create(
                tenant=tenant,
                user=user,
                defaults={'role': user_data['role'], 'phone': '+1-555-9999'}
            )

    # Create tenant-specific users
    print("\nTenant-Specific Users:")
    for tenant, users in tenant_users.items():
        print(f"\n  {tenant.name}:")
        for user_data in users:
            user, created = User.objects.get_or_create(
                username=user_data['username'],
                defaults={
                    'first_name': user_data['first_name'],
                    'last_name': user_data['last_name']
                }
            )
            if created:
                user.set_password(user_data['password'])
                user.save()

            set_current_tenant(tenant)
            profile, _ = UserProfile.objects.get_or_create(
                tenant=tenant,
                user=user,
                defaults={'role': user_data['role'], 'phone': '+1-555-8888'}
            )
            print(f"    [{user_data['username']}] - {user_data['role']}")

    set_current_tenant(None)
    print(f"\nTotal users created: {User.objects.count()}")


def create_rooms(tenant, prefix, floors=3, rooms_per_floor=5):
    """Create rooms for a hotel"""
    set_current_tenant(tenant)

    room_types = [RoomType.SINGLE, RoomType.DOUBLE, RoomType.DOUBLE, RoomType.SUITE, RoomType.DELUXE]
    capacities = [1, 2, 2, 4, 4]
    prices = [Decimal('80.00'), Decimal('120.00'), Decimal('120.00'), Decimal('200.00'), Decimal('300.00')]

    created_count = 0
    for floor in range(1, floors + 1):
        for room_num in range(1, rooms_per_floor + 1):
            idx = (room_num - 1) % len(room_types)
            room_number = f"{prefix}{floor}0{room_num}"

            room, created = Room.objects.get_or_create(
                tenant=tenant,
                room_number=room_number,
                defaults={
                    'room_type': room_types[idx],
                    'status': RoomStatus.AVAILABLE,
                    'floor': floor,
                    'capacity': capacities[idx],
                    'price_per_night': prices[idx],
                    'description': f'{room_types[idx].label} room on floor {floor}',
                    'amenities': ['WiFi', 'TV', 'AC', 'Mini Bar'] if idx >= 3 else ['WiFi', 'TV', 'AC']
                }
            )
            if created:
                created_count += 1

    set_current_tenant(None)
    return created_count


def create_all_rooms(tenants):
    """Create rooms for all hotels"""
    print_section("Creating Rooms")

    room_configs = [
        (tenants[0], '', 4, 6),  # Grand Plaza: 4 floors, 6 rooms/floor
        (tenants[1], 'S', 3, 5),  # Seaside: 3 floors, 5 rooms/floor (prefix S)
        (tenants[2], 'M', 2, 4),  # Mountain: 2 floors, 4 rooms/floor (prefix M)
    ]

    for tenant, prefix, floors, rooms_per_floor in room_configs:
        count = create_rooms(tenant, prefix, floors, rooms_per_floor)
        print(f"  {tenant.name}: Created {count} rooms ({floors} floors × {rooms_per_floor} rooms)")

    total_rooms = sum(Room.objects.filter(tenant=t).count() for t in tenants)
    print(f"\nTotal rooms across all hotels: {total_rooms}")


def create_reservations_and_payments(tenants):
    """Create sample reservations with different statuses, payments, and invoices"""
    print_section("Creating Reservations, Payments & Invoices")

    frontdesk = User.objects.get(username='frontdesk')

    for tenant in tenants:
        set_current_tenant(tenant)
        rooms = list(Room.objects.all()[:6])

        print(f"\n  {tenant.name}:")

        # Reservation 1: Checked in (with partial payment)
        res1 = Reservation.objects.create(
            tenant=tenant,
            room=rooms[0],
            guest_name='John Smith',
            guest_email='john.smith@email.com',
            guest_phone='+1-555-1001',
            check_in_date=date.today() - timedelta(days=1),
            check_out_date=date.today() + timedelta(days=2),
            number_of_guests=2,
            total_amount=Decimal('360.00'),
            paid_amount=Decimal('180.00'),
            status=ReservationStatus.CHECKED_IN,
            actual_check_in=datetime.now() - timedelta(days=1),
            special_requests='Late checkout if possible'
        )
        rooms[0].status = RoomStatus.OCCUPIED
        rooms[0].save()

        # Payment for res1
        Payment.objects.create(
            tenant=tenant,
            reservation=res1,
            amount=Decimal('180.00'),
            payment_method=PaymentMethod.CREDIT_CARD,
            payment_type=PaymentType.DEPOSIT,
            status=PaymentStatus.COMPLETED,
            processed_by=frontdesk,
            processed_at=datetime.now() - timedelta(days=1)
        )
        print(f"    - {res1.guest_name}: Checked in (Partial payment)")

        # Reservation 2: Confirmed (with full payment)
        res2 = Reservation.objects.create(
            tenant=tenant,
            room=rooms[1],
            guest_name='Emily Johnson',
            guest_email='emily.j@email.com',
            guest_phone='+1-555-1002',
            check_in_date=date.today() + timedelta(days=1),
            check_out_date=date.today() + timedelta(days=4),
            number_of_guests=2,
            total_amount=Decimal('360.00'),
            paid_amount=Decimal('360.00'),
            status=ReservationStatus.CONFIRMED,
            special_requests='High floor, quiet room'
        )
        rooms[1].status = RoomStatus.RESERVED
        rooms[1].save()

        Payment.objects.create(
            tenant=tenant,
            reservation=res2,
            amount=Decimal('360.00'),
            payment_method=PaymentMethod.DEBIT_CARD,
            payment_type=PaymentType.FULL_PAYMENT,
            status=PaymentStatus.COMPLETED,
            processed_by=frontdesk,
            processed_at=datetime.now() - timedelta(hours=5)
        )
        print(f"    - {res2.guest_name}: Confirmed for tomorrow (Fully paid)")

        # Reservation 3: Pending (no payment)
        res3 = Reservation.objects.create(
            tenant=tenant,
            room=rooms[2],
            guest_name='Michael Brown',
            guest_email='m.brown@email.com',
            guest_phone='+1-555-1003',
            check_in_date=date.today() + timedelta(days=3),
            check_out_date=date.today() + timedelta(days=5),
            number_of_guests=1,
            total_amount=Decimal('160.00'),
            paid_amount=Decimal('0.00'),
            status=ReservationStatus.PENDING
        )
        print(f"    - {res3.guest_name}: Pending (No payment)")

        # Reservation 4: Checked out (with invoice)
        res4 = Reservation.objects.create(
            tenant=tenant,
            room=rooms[3],
            guest_name='Sarah Wilson',
            guest_email='sarah.w@email.com',
            guest_phone='+1-555-1004',
            check_in_date=date.today() - timedelta(days=3),
            check_out_date=date.today() - timedelta(days=1),
            number_of_guests=2,
            total_amount=Decimal('240.00'),
            paid_amount=Decimal('240.00'),
            status=ReservationStatus.CHECKED_OUT,
            actual_check_in=datetime.now() - timedelta(days=3),
            actual_check_out=datetime.now() - timedelta(days=1)
        )

        Payment.objects.create(
            tenant=tenant,
            reservation=res4,
            amount=Decimal('240.00'),
            payment_method=PaymentMethod.CASH,
            payment_type=PaymentType.FULL_PAYMENT,
            status=PaymentStatus.COMPLETED,
            processed_by=frontdesk,
            processed_at=datetime.now() - timedelta(days=3)
        )

        # Create invoice for checked out reservation
        Invoice.objects.create(
            tenant=tenant,
            reservation=res4,
            invoice_number=f'INV-{tenant.id}-{res4.id:04d}',
            status=InvoiceStatus.PAID,
            room_charges=Decimal('240.00'),
            tax_amount=Decimal('24.00'),
            discount_amount=Decimal('0.00'),
            total_amount=Decimal('264.00'),
            issued_at=datetime.now() - timedelta(days=1),
            issued_by=frontdesk
        )
        print(f"    - {res4.guest_name}: Checked out (With invoice)")

        # Reservation 5: Cancelled (with refund)
        res5 = Reservation.objects.create(
            tenant=tenant,
            room=rooms[4],
            guest_name='David Lee',
            guest_email='david.lee@email.com',
            guest_phone='+1-555-1005',
            check_in_date=date.today() + timedelta(days=7),
            check_out_date=date.today() + timedelta(days=10),
            number_of_guests=2,
            total_amount=Decimal('360.00'),
            paid_amount=Decimal('50.00'),
            status=ReservationStatus.CANCELLED
        )

        # Deposit payment
        Payment.objects.create(
            tenant=tenant,
            reservation=res5,
            amount=Decimal('100.00'),
            payment_method=PaymentMethod.CREDIT_CARD,
            payment_type=PaymentType.DEPOSIT,
            status=PaymentStatus.COMPLETED,
            processed_by=frontdesk,
            processed_at=datetime.now() - timedelta(days=2)
        )

        # Refund (partial)
        Payment.objects.create(
            tenant=tenant,
            reservation=res5,
            amount=Decimal('50.00'),
            payment_method=PaymentMethod.CREDIT_CARD,
            payment_type=PaymentType.REFUND,
            status=PaymentStatus.COMPLETED,
            processed_by=frontdesk,
            refund_reason='Cancellation - 50% refund policy',
            refunded_by=frontdesk,
            refunded_at=datetime.now() - timedelta(hours=2)
        )
        print(f"    - {res5.guest_name}: Cancelled (Partial refund)")

    set_current_tenant(None)
    total_reservations = Reservation.objects.count()
    total_payments = Payment.objects.count()
    total_invoices = Invoice.objects.count()
    print(f"\nTotals: {total_reservations} reservations, {total_payments} payments, {total_invoices} invoices")


def create_housekeeping_tasks(tenants):
    """Create housekeeping tasks"""
    print_section("Creating Housekeeping Tasks")

    for tenant in tenants:
        set_current_tenant(tenant)

        # Get housekeeping user if exists
        housekeeper_profile = UserProfile.objects.filter(
            tenant=tenant,
            role=UserRole.HOUSEKEEPING
        ).first()

        if not housekeeper_profile:
            print(f"  {tenant.name}: No housekeeping staff, skipping tasks")
            continue

        housekeeper = housekeeper_profile.user
        rooms = list(Room.objects.all()[:5])

        print(f"\n  {tenant.name}:")

        # Task 1: Urgent cleaning for checked-out room
        task1 = HousekeepingTask.objects.create(
            tenant=tenant,
            room=rooms[0],
            task_type=TaskType.CLEANING,
            priority=TaskPriority.URGENT,
            status=TaskStatus.PENDING,
            assigned_to=housekeeper,
            description='Deep cleaning after checkout',
            scheduled_for=datetime.now()
        )
        print(f"    - URGENT: Clean {rooms[0].room_number} (Pending)")

        # Task 2: Maintenance in progress
        task2 = HousekeepingTask.objects.create(
            tenant=tenant,
            room=rooms[1],
            task_type=TaskType.MAINTENANCE,
            priority=TaskPriority.HIGH,
            status=TaskStatus.IN_PROGRESS,
            assigned_to=housekeeper,
            description='Fix leaking faucet in bathroom',
            scheduled_for=datetime.now() - timedelta(hours=2),
            started_at=datetime.now() - timedelta(hours=1)
        )
        rooms[1].status = RoomStatus.MAINTENANCE
        rooms[1].save()
        print(f"    - HIGH: Maintenance {rooms[1].room_number} (In Progress)")

        # Task 3: Completed cleaning
        task3 = HousekeepingTask.objects.create(
            tenant=tenant,
            room=rooms[2],
            task_type=TaskType.CLEANING,
            priority=TaskPriority.NORMAL,
            status=TaskStatus.COMPLETED,
            assigned_to=housekeeper,
            description='Regular turnover cleaning',
            scheduled_for=datetime.now() - timedelta(hours=5),
            started_at=datetime.now() - timedelta(hours=4),
            completed_at=datetime.now() - timedelta(hours=3)
        )
        print(f"    - NORMAL: Clean {rooms[2].room_number} (Completed)")

        # Task 4: Pending inspection
        task4 = HousekeepingTask.objects.create(
            tenant=tenant,
            room=rooms[3],
            task_type=TaskType.INSPECTION,
            priority=TaskPriority.LOW,
            status=TaskStatus.PENDING,
            assigned_to=housekeeper,
            description='Weekly quality inspection',
            scheduled_for=datetime.now() + timedelta(hours=2)
        )
        print(f"    - LOW: Inspect {rooms[3].room_number} (Pending)")

    set_current_tenant(None)
    total_tasks = HousekeepingTask.objects.count()
    print(f"\nTotal housekeeping tasks: {total_tasks}")


def print_summary(tenants):
    """Print summary of demo data"""
    print_section("Demo Setup Summary")

    print("Hotels:")
    for tenant in tenants:
        set_current_tenant(tenant)
        rooms = Room.objects.count()
        reservations = Reservation.objects.count()
        payments = Payment.objects.count()
        tasks = HousekeepingTask.objects.count()

        print(f"\n  {tenant.name}:")
        print(f"    - Rooms: {rooms}")
        print(f"    - Reservations: {reservations}")
        print(f"    - Payments: {payments}")
        print(f"    - Housekeeping Tasks: {tasks}")

    set_current_tenant(None)

    print(f"\n\nSystem Totals:")
    print(f"  - Hotels: {Tenant.objects.count()}")
    print(f"  - Users: {User.objects.count()}")
    print(f"  - User Profiles: {UserProfile.objects.count()}")
    print(f"  - Rooms: {Room.objects.count()}")
    print(f"  - Reservations: {Reservation.objects.count()}")
    print(f"  - Payments: {Payment.objects.count()}")
    print(f"  - Invoices: {Invoice.objects.count()}")
    print(f"  - Housekeeping Tasks: {HousekeepingTask.objects.count()}")

    print("\n\n" + "="*60)
    print("  Demo Credentials")
    print("="*60)
    print("\nGlobal Access (all hotels):")
    print("  - Admin:   admin / admin123")
    print("  - Manager: manager / manager123")

    print("\nGrand Plaza Hotel:")
    print("  - Front Desk:   frontdesk / frontdesk123")
    print("  - Housekeeper:  housekeeper / housekeeper123")

    print("\nSeaside Resort & Spa:")
    print("  - Front Desk:   frontdesk2 / frontdesk123")
    print("  - Housekeeper:  housekeeper2 / housekeeper123")

    print("\nMountain View Lodge:")
    print("  - Front Desk:   frontdesk3 / frontdesk123")

    print("\n\nAccess the system at: http://localhost:8000/login/")
    print("="*60 + "\n")


def main():
    """Main demo setup function"""
    print("\n" + "="*60)
    print("  JARAS HOTEL MANAGEMENT SYSTEM")
    print("  Complete Demo Setup")
    print("="*60)

    try:
        # Create all demo data
        tenants = create_tenants()
        create_users_and_profiles(tenants)
        create_all_rooms(tenants)
        create_reservations_and_payments(tenants)
        create_housekeeping_tasks(tenants)

        # Print summary
        print_summary(tenants)

        print("\nDemo setup completed successfully!")
        return 0

    except Exception as e:
        print(f"\n\nERROR: Demo setup failed!")
        print(f"Error: {str(e)}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == '__main__':
    exit(main())
