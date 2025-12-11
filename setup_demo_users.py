"""
Script to create demo users with different roles for testing.
Run: python setup_demo_users.py
"""
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from django.contrib.auth.models import User
from hotels.models import Tenant, UserProfile, UserRole


def create_demo_users():
    """Create demo users with different roles for each tenant"""

    # Get all tenants
    tenants = Tenant.objects.all()

    if not tenants:
        print("[ERROR] No tenants found. Please run setup_demo_data.py first.")
        return

    print("=" * 60)
    print("Creating Demo Users with Profiles")
    print("=" * 60)

    # Define demo users
    demo_users = [
        {
            'username': 'admin',
            'email': 'admin@jaras.com',
            'first_name': 'Admin',
            'last_name': 'User',
            'password': 'admin123',
            'role': UserRole.ADMIN
        },
        {
            'username': 'manager',
            'email': 'manager@jaras.com',
            'first_name': 'Manager',
            'last_name': 'Smith',
            'password': 'manager123',
            'role': UserRole.MANAGER
        },
        {
            'username': 'frontdesk',
            'email': 'frontdesk@jaras.com',
            'first_name': 'John',
            'last_name': 'Receptionist',
            'password': 'frontdesk123',
            'role': UserRole.FRONT_DESK
        },
        {
            'username': 'housekeeper',
            'email': 'housekeeper@jaras.com',
            'first_name': 'Maria',
            'last_name': 'Cleaner',
            'password': 'housekeeper123',
            'role': UserRole.HOUSEKEEPING
        },
    ]

    for user_data in demo_users:
        # Create or get user
        user, created = User.objects.get_or_create(
            username=user_data['username'],
            defaults={
                'email': user_data['email'],
                'first_name': user_data['first_name'],
                'last_name': user_data['last_name'],
                'is_staff': user_data['role'] in [UserRole.ADMIN, UserRole.MANAGER],
                'is_superuser': user_data['role'] == UserRole.ADMIN
            }
        )

        if created:
            user.set_password(user_data['password'])
            user.save()
            print(f"\n[OK] Created user: {user.username}")
        else:
            print(f"\n[OK] User exists: {user.username}")

        # Create profile for each tenant
        for tenant in tenants:
            profile, profile_created = UserProfile.objects.get_or_create(
                user=user,
                tenant=tenant,
                defaults={
                    'role': user_data['role'],
                    'phone': '+1234567890',
                    'is_active': True
                }
            )

            if profile_created:
                print(f"    - Created {user_data['role']} profile for {tenant.name}")
            else:
                print(f"    - Profile already exists for {tenant.name}")

    print("\n" + "=" * 60)
    print("Demo Users Created Successfully!")
    print("=" * 60)
    print("\nLogin Credentials:")
    print("-" * 60)
    for user_data in demo_users:
        print(f"Username: {user_data['username']:<15} Password: {user_data['password']:<15} Role: {user_data['role']}")
    print("-" * 60)

    print("\nNOTE: All users can access all tenants. Select a tenant after login.")
    print("\nYou can now start the server and login with any of these accounts.")


if __name__ == "__main__":
    create_demo_users()
