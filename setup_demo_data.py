"""
Script to create demo data for the Jaras Hotel Management System.
Run this after migrations: python setup_demo_data.py
"""

import os
import django
from decimal import Decimal

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from hotels.models import Tenant, Room, Reservation, RoomType, RoomStatus, ReservationStatus
from hotels.middleware import set_current_tenant
from datetime import date, timedelta


def create_demo_data():
    print("Creating demo data for Jaras Hotel Management System...\n")

    tenant1, created1 = Tenant.objects.get_or_create(
        slug="grand-plaza",
        defaults={
            "name": "Grand Plaza Hotel",
            "subdomain": "grandplaza",
            "contact_email": "info@grandplaza.com",
            "contact_phone": "+1-555-0100",
            "address": "Kingdom Centre, Olaya St, Al Olaya, Riyadh 11321, Saudi Arabia",
            "is_active": True
        }
    )
    if created1:
        print(f"[OK] Created tenant: {tenant1.name}")
    else:
        print(f"[OK] Using existing tenant: {tenant1.name}")

    tenant2, created2 = Tenant.objects.get_or_create(
        slug="seaside-resort",
        defaults={
            "name": "Seaside Resort",
            "subdomain": "seaside",
            "contact_email": "reservations@seasideresort.com",
            "contact_phone": "+1-555-0200",
            "address": "Area, Makkah Al Mukarramah Rd, Al Hada, Riyadh 11493, Saudi Arabia",
            "is_active": True
        }
    )
    if created2:
        print(f"[OK] Created tenant: {tenant2.name}")
    else:
        print(f"[OK] Using existing tenant: {tenant2.name}")

    set_current_tenant(tenant1)

    room_configs = [
        ('101', RoomType.SINGLE, 1, 1, Decimal('80.00'), 'Cozy single room with city view'),
        ('102', RoomType.SINGLE, 1, 1, Decimal('80.00'), 'Cozy single room with garden view'),
        ('103', RoomType.DOUBLE, 1, 2, Decimal('120.00'), 'Spacious double room with balcony'),
        ('104', RoomType.DOUBLE, 1, 2, Decimal('120.00'), 'Spacious double room with city view'),
        ('105', RoomType.SUITE, 1, 4, Decimal('250.00'), 'Luxury suite with living room'),
        ('201', RoomType.DOUBLE, 2, 2, Decimal('150.00'), 'Premium double room'),
        ('202', RoomType.DOUBLE, 2, 2, Decimal('150.00'), 'Premium double room with balcony'),
        ('203', RoomType.DELUXE, 2, 3, Decimal('200.00'), 'Deluxe room with panoramic view'),
        ('204', RoomType.DELUXE, 2, 3, Decimal('200.00'), 'Deluxe room with sea view'),
        ('205', RoomType.SUITE, 2, 4, Decimal('280.00'), 'Executive suite with kitchen'),
        ('301', RoomType.SUITE, 3, 4, Decimal('300.00'), 'Presidential suite'),
        ('302', RoomType.EXECUTIVE, 3, 6, Decimal('400.00'), 'Executive suite with conference room'),
    ]

    rooms = []
    for room_num, room_type, floor, capacity, price, desc in room_configs:
        room = Room.objects.create(
            tenant=tenant1,
            room_number=room_num,
            room_type=room_type,
            status=RoomStatus.AVAILABLE,
            floor=floor,
            capacity=capacity,
            price_per_night=price,
            description=desc,
            amenities=['WiFi', 'TV', 'Air Conditioning', 'Mini Bar'],
            is_active=True
        )
        rooms.append(room)

    print(f"[OK] Created {len(rooms)} rooms for {tenant1.name}")

    tomorrow = date.today() + timedelta(days=1)
    next_week = date.today() + timedelta(days=7)

    reservations = [
        (rooms[2], "Ahmed Hassan", "ahmed@example.com", "+971-50-123-4567", tomorrow, tomorrow + timedelta(days=3), 2, ReservationStatus.CONFIRMED),
        (rooms[4], "Sarah Johnson", "sarah@example.com", "+971-50-234-5678", tomorrow, tomorrow + timedelta(days=5), 3, ReservationStatus.CONFIRMED),
        (rooms[5], "Mohammed Ali", "mohammed@example.com", "+971-50-345-6789", next_week, next_week + timedelta(days=2), 2, ReservationStatus.CONFIRMED),
    ]

    for room, name, email, phone, check_in, check_out, guests, status in reservations:
        nights = (check_out - check_in).days
        total_amount = room.price_per_night * Decimal(nights)

        Reservation.objects.create(
            tenant=tenant1,
            room=room,
            guest_name=name,
            guest_email=email,
            guest_phone=phone,
            check_in_date=check_in,
            check_out_date=check_out,
            number_of_guests=guests,
            total_amount=total_amount,
            paid_amount=Decimal('0.00'),
            status=status,
            special_requests="",
        )

    print(f"[OK] Created {len(reservations)} sample reservations for {tenant1.name}")

    set_current_tenant(tenant2)

    rooms2 = []
    for i in range(1, 9):
        room = Room.objects.create(
            tenant=tenant2,
            room_number=f"B{i}",
            room_type=RoomType.DOUBLE if i <= 5 else RoomType.SUITE,
            status=RoomStatus.AVAILABLE,
            floor=1,
            capacity=2 if i <= 5 else 4,
            price_per_night=Decimal('100.00') if i <= 5 else Decimal('180.00'),
            description=f"Beachfront room with ocean view",
            amenities=['WiFi', 'TV', 'Beach Access', 'Mini Bar'],
            is_active=True
        )
        rooms2.append(room)

    print(f"[OK] Created {len(rooms2)} rooms for {tenant2.name}")

    set_current_tenant(None)

    print("\n" + "="*60)
    print("Demo data created successfully!")
    print("="*60)
    print("\nTenants created:")
    print(f"  1. {tenant1.name} - {tenant1.subdomain}")
    print(f"  2. {tenant2.name} - {tenant2.subdomain}")
    print(f"\nYou can now:")
    print("  1. Run: python manage.py runserver")
    print("  2. Visit: http://localhost:8000/select-hotel/")
    print("  3. Select a hotel and explore the system")
    print("\nFor admin access:")
    print("  - Run: python manage.py createsuperuser")
    print("  - Visit: http://localhost:8000/admin/")
    print()


if __name__ == '__main__':
    print("\n" + "="*60)
    print("Jaras Hotel Management - Demo Data Setup")
    print("="*60 + "\n")

    try:
        create_demo_data()
    except Exception as e:
        print(f"\n[ERROR] Error: {e}")
        print("\nMake sure you've run migrations first:")
        print("  python manage.py makemigrations")
        print("  python manage.py migrate")
        import traceback
        traceback.print_exc()
