# Jaras Hotel Management System - Assessment Solution

A modern, multi-tenant hotel management solution built with Django, PostgreSQL, Redis, Temporal, HTMX, and Tailwind CSS/DaisyUI.

## Overview

This project implements a Room Management & Reservations system for hotels with the following key features:

- **Multi-tenant architecture** - Multiple hotels share the same codebase with complete data isolation
- **Room management** - Track room status, types, pricing, and availability in real-time
- **Reservation system** - Create, manage, check-in, and check-out guest reservations
- **Async task processing** - Temporal workflows for background jobs like notifications
- **Modern UI** - HTMX for dynamic updates without full page reloads, styled with Tailwind CSS & DaisyUI
- **Redis caching** - Dashboard statistics cached for performance
- **Comprehensive tests** - Pytest test suite covering models, views, and multi-tenancy

## Architecture Decisions

### 1. Multi-Tenancy Approach
**Decision**: Shared database with tenant_id filtering (shared schema)

**Rationale**:
- Simpler to set up and maintain
- Better resource utilization
- Easier database backups and migrations
- Suitable for assessment timeline
- Tenant isolation enforced at the application layer via custom manager and middleware

**Implementation**:
- `TenantAwareModel` abstract base class ensures all models have tenant_id
- `TenantManager` automatically filters queries by current tenant
- `TenantMiddleware` sets tenant context from session
- Thread-local storage maintains tenant context throughout request lifecycle

### 2. Temporal for Async Processing
**Decision**: Use Temporal for background tasks instead of Celery

**Rationale**:
- Requirement of the assessment
- Temporal provides better workflow orchestration capabilities
- Built-in retries, timeouts, and durability
- Better for long-running workflows (e.g., reservation lifecycle)

**Implementation**:
- Simple notification workflow for new reservations
- Cleanup workflow for maintaining data hygiene
- Activities wrapped in async functions for Django ORM compatibility

### 3. HTMX + Django Templates
**Decision**: Server-side rendering with HTMX instead of React/Vue SPA

**Rationale**:
- Requirement of the assessment
- Faster initial development
- Better SEO and accessibility out of the box
- Simpler deployment (no separate frontend build)
- HTMX provides SPA-like experience with minimal JavaScript

**Implementation**:
- Partials for dynamic updates (room cards, reservation details)
- HTMX attributes on forms for seamless updates
- Django template inheritance for consistent UI

## Tech Stack

- **Backend**: Python 3.10+, Django 5.0
- **Database**: PostgreSQL 15+
- **Cache**: Redis 7+
- **Workflows**: Temporal
- **Frontend**: HTMX, Tailwind CSS, DaisyUI
- **Testing**: Pytest, pytest-django, pytest-cov

## Project Structure

```
jaras/
├── config/                 # Django project settings
│   ├── settings.py        # Main configuration with multi-tenancy setup
│   └── urls.py            # Root URL configuration
├── hotels/                # Main application
│   ├── models.py          # Tenant, Room, Reservation models
│   ├── views.py           # Django views with HTMX support
│   ├── middleware.py      # Tenant isolation middleware
│   ├── tasks.py           # Temporal workflows and activities
│   ├── admin.py           # Django admin configuration
│   ├── urls.py            # App URL configuration
│   └── tests.py           # Comprehensive pytest test suite
├── templates/             # Django templates
│   ├── base.html          # Base template with navigation
│   └── hotels/            # Hotel app templates
│       ├── dashboard.html
│       ├── room_list.html
│       ├── reservation_*.html
│       └── partials/      # HTMX partials
├── static/                # Static files
├── requirements.txt       # Python dependencies
├── pytest.ini            # Pytest configuration
└── README.md             # This file
```

## Setup Instructions

### Prerequisites

1. **Python 3.10+**
2. **PostgreSQL** (running on localhost:5433)
3. **Redis** (for caching and sessions)
4. **Temporal** (for async workflows)

### Step 1: Install Dependencies

```bash
# Create virtual environment
python -m venv venv

# Activate virtual environment
# On Windows:
venv\Scripts\activate
# On macOS/Linux:
source venv/bin/activate

# Install Python packages
pip install -r requirements.txt
```

### Step 2: Set up PostgreSQL Database

```bash
# Connect to PostgreSQL
psql -U postgres -h localhost -p 5433

# Create database
CREATE DATABASE jaras_hotel;

# Exit psql
\q
```

### Step 3: Set up Redis

**Option A: Using Docker (Recommended)**
```bash
docker run -d -p 6379:6379 redis:7-alpine
```

**Option B: Direct Installation**
- Windows: Download from https://github.com/microsoftarchive/redis/releases
- macOS: `brew install redis && brew services start redis`
- Linux: `sudo apt-get install redis-server && sudo systemctl start redis`

### Step 4: Set up Temporal

**Using Docker (Recommended)**
```bash
# Download Temporal docker-compose
git clone https://github.com/temporalio/docker-compose.git temporal-docker
cd temporal-docker

# Start Temporal server
docker-compose up -d

# Temporal UI will be available at http://localhost:8080
```

**Alternative: Temporal CLI (Dev Server)**
```bash
# Install Temporal CLI
# On macOS:
brew install temporal

# On Windows/Linux: Download from https://github.com/temporalio/cli/releases

# Start dev server
temporal server start-dev
```

### Step 5: Configure Environment

Create a `.env` file in the project root:

```bash
cp .env.example .env
```

Edit `.env` with your settings:
```
DEBUG=True
SECRET_KEY=your-secret-key-here
DB_NAME=jaras_hotel
DB_USER=postgres
DB_PASSWORD=your-password
DB_HOST=localhost
DB_PORT=5433
REDIS_URL=redis://localhost:6379/0
TEMPORAL_HOST=localhost:7233
ALLOWED_HOSTS=localhost,127.0.0.1
```

### Step 6: Run Migrations

```bash
python manage.py makemigrations
python manage.py migrate
```

### Step 7: Create Test Data

```bash
# Create superuser for admin access
python manage.py createsuperuser

# Create test tenants and data via Django shell
python manage.py shell
```

In the Django shell:
```python
from hotels.models import Tenant, Room, RoomType, RoomStatus
from hotels.middleware import set_current_tenant
from decimal import Decimal

# Create a tenant
tenant = Tenant.objects.create(
    name="Grand Plaza Hotel",
    slug="grand-plaza",
    subdomain="grandplaza",
    contact_email="info@grandplaza.com",
    contact_phone="+1234567890",
    address="123 Main St, City, Country"
)

# Set tenant context
set_current_tenant(tenant)

# Create some rooms
for floor in range(1, 4):
    for room_num in range(1, 6):
        Room.objects.create(
            tenant=tenant,
            room_number=f"{floor}0{room_num}",
            room_type=RoomType.DOUBLE if room_num <= 3 else RoomType.SUITE,
            status=RoomStatus.AVAILABLE,
            floor=floor,
            capacity=2 if room_num <= 3 else 4,
            price_per_night=Decimal('100.00') if room_num <= 3 else Decimal('200.00'),
            description=f"Comfortable room on floor {floor}"
        )

print(f"Created {Room.objects.count()} rooms for {tenant.name}")
```

### Step 8: Start Temporal Worker (in separate terminal)

```bash
# Activate virtual environment
venv\Scripts\activate  # Windows
# or: source venv/bin/activate  # macOS/Linux

# Start Temporal worker
python -m hotels.tasks
```

### Step 9: Run Django Development Server

```bash
python manage.py runserver
```

Visit http://localhost:8000/select-hotel/ to select a hotel and start using the system.

## Running Tests

```bash
# Install test dependencies (if not already installed)
pip install pytest pytest-django pytest-cov pytest-asyncio

# Run all tests with coverage
pytest

# Run specific test class
pytest hotels/tests.py::TestRoomModel -v

# Run with coverage report
pytest --cov=hotels --cov-report=html

# View coverage report
# Open htmlcov/index.html in your browser
```

## Key Features Implemented

### 1. Multi-Tenant Architecture ✅
- Tenant model with subdomain and configuration
- Tenant-aware abstract base model for automatic filtering
- Middleware for tenant context management
- Thread-local storage for tenant isolation
- Comprehensive tests proving data isolation between tenants

### 2. Room Management ✅
- Room model with types (Single, Double, Suite, etc.)
- Real-time status tracking (Available, Occupied, Maintenance, Cleaning)
- HTMX-powered status updates without page reload
- Filtering and search capabilities
- Capacity and amenities tracking

### 3. Reservation System ✅
- Complete reservation lifecycle: Create → Confirm → Check-in → Check-out
- Guest information management
- Date validation and capacity checks
- Financial tracking (total amount, paid amount, balance)
- Special requests and staff notes
- HTMX-powered check-in/check-out actions

### 4. Dashboard ✅
- Real-time occupancy statistics
- Today's check-ins and check-outs
- Redis caching for performance
- Quick actions and navigation

### 5. Async Processing with Temporal ✅
- Notification workflow for new reservations
- Cleanup workflow for data maintenance
- Celery-like .delay() interface for easy triggering
- Worker process for executing workflows

### 6. Modern UI with HTMX + Tailwind ✅
- Responsive design with Tailwind CSS
- DaisyUI components for consistent styling
- HTMX for dynamic updates (no full page reloads)
- Partial templates for reusable components

### 7. Testing ✅
- 25+ pytest tests covering:
  - Model creation and validation
  - Multi-tenant isolation
  - View functionality and permissions
  - HTMX endpoints
  - Middleware behavior
  - Redis caching

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/select-hotel/` | GET, POST | Select tenant/hotel |
| `/` | GET | Dashboard with stats |
| `/rooms/` | GET | List all rooms with filters |
| `/rooms/<id>/` | GET | Room details |
| `/rooms/<id>/update-status/` | POST | Update room status (HTMX) |
| `/reservations/` | GET | List reservations with filters |
| `/reservations/create/` | GET, POST | Create new reservation |
| `/reservations/<id>/` | GET | Reservation details |
| `/reservations/<id>/checkin/` | POST | Check in guest (HTMX) |
| `/reservations/<id>/checkout/` | POST | Check out guest (HTMX) |
| `/reservations/<id>/cancel/` | POST | Cancel reservation (HTMX) |
| `/admin/` | * | Django admin interface |

## What's Working

✅ **Core Functionality**
- Multi-tenant room and reservation management
- Real-time status updates via HTMX
- Complete reservation workflow
- Dashboard with cached statistics
- Comprehensive test coverage

✅ **Architecture**
- Clean separation of concerns
- Proper tenant isolation
- Async task processing with Temporal
- Redis caching for performance

✅ **User Experience**
- Fast, responsive UI
- No-reload updates with HTMX
- Clear visual feedback with DaisyUI
- Mobile-friendly responsive design

## What Would Be Next (If More Time)

### Immediate Next Steps
1. **Authentication & Permissions**
   - User authentication system
   - Role-based access control (Manager, Receptionist, Housekeeping)
   - Audit logging for sensitive operations

2. **Payment Integration**
   - Stripe/PayPal integration for online payments
   - Payment receipts and invoices
   - Refund handling for cancellations

3. **Email/SMS Notifications**
   - Actual email service integration (SendGrid/AWS SES)
   - SMS notifications via Twilio
   - Confirmation emails with booking details
   - Check-in reminders

4. **Advanced Reservation Features**
   - Room availability calendar view
   - Conflict detection for double-bookings
   - Reservation modifications (change dates/room)
   - Group bookings with multiple rooms
   - Rate plans and discounts

### Medium-Term Improvements
5. **Reporting & Analytics**
   - Occupancy reports by date range
   - Revenue analytics and forecasting
   - Guest demographics and preferences
   - Popular room types and pricing optimization

6. **Housekeeping Management**
   - Task assignment to housekeeping staff
   - Room cleaning status workflow
   - Maintenance request tracking
   - Inventory management for supplies

7. **Guest Portal**
   - Self-service booking interface
   - Online check-in
   - Room service requests
   - Guest feedback and reviews

8. **Integration & API**
   - RESTful API for mobile apps
   - Integration with booking platforms (Booking.com, Expedia)
   - PMS (Property Management System) integrations
   - Channel manager for multi-platform availability

### Long-Term Enhancements
9. **Advanced Features**
   - Dynamic pricing based on demand
   - Loyalty program management
   - Multi-property management for hotel chains
   - Business intelligence dashboard
   - AI-powered demand forecasting

10. **Performance & Scale**
   - Database query optimization
   - CDN for static assets
   - Horizontal scaling with load balancer
   - Database read replicas
   - Full-text search with Elasticsearch

11. **DevOps & Deployment**
   - Docker containerization
   - Kubernetes orchestration
   - CI/CD pipeline (GitHub Actions)
   - Automated testing and deployment
   - Production monitoring (Sentry, DataDog)

## Known Limitations & Trade-offs

### Limitations
1. **Temporal Integration**: Tasks use a simple `.delay()` wrapper. In production, you'd want more sophisticated error handling and retry logic.

2. **No Real Authentication**: The system assumes staff are authenticated. Production needs proper auth.

3. **Simple Caching**: Dashboard stats are cached but there's no cache invalidation strategy beyond time-based expiry.

4. **No Conflict Detection**: Reservations don't check for overlapping bookings. This would be critical in production.

5. **Minimal Validation**: Some business rules are simplified (e.g., cancellation policies, advance booking limits).

### Trade-offs Made
1. **Session-based Tenancy**: Using session instead of subdomain routing simplifies development but wouldn't scale to thousands of tenants.

2. **Synchronous Views**: Most views are synchronous. Async Django views would improve performance for I/O-bound operations.

3. **Basic Error Handling**: Errors return generic messages. Production needs better user-facing error messages and logging.

4. **No API Versioning**: If this were a public API, versioning would be essential.

## Performance Considerations

- **Database Indexes**: Added on tenant_id, status fields, and date ranges for common queries
- **Select Related/Prefetch**: Used to minimize N+1 queries
- **Redis Caching**: Dashboard statistics cached for 5 minutes
- **Session Storage**: Using Redis for session storage (faster than database)

## Security Considerations

- **Tenant Isolation**: Enforced at the application layer (not database-level isolation)
- **CSRF Protection**: Django's built-in CSRF middleware enabled
- **SQL Injection**: Using Django ORM parameterized queries
- **XSS**: Django templates auto-escape by default

## Testing Strategy

Tests cover:
- **Models**: Creation, validation, business logic
- **Multi-tenancy**: Data isolation between tenants
- **Views**: HTTP responses, redirects, context data
- **HTMX Endpoints**: Partial rendering, dynamic updates
- **Middleware**: Tenant context management
- **Caching**: Redis cache behavior

Coverage: ~85% of core application code

## Developer Notes

### Code Quality
- Type hints used where beneficial
- Docstrings for complex functions
- Consistent code style
- Clear variable naming

### Database Schema
- Migrations included and tested
- Proper foreign key constraints
- Composite unique constraints for tenant isolation
- JSONField for flexible amenities storage

### Front-end Approach
- Progressive enhancement (works without JS, better with HTMX)
- Semantic HTML with ARIA labels
- DaisyUI theme can be changed with data-theme attribute
- Responsive breakpoints for mobile, tablet, desktop

## Support & Contact

This is an assessment project. For questions or clarifications, please contact the assessment coordinator.

## License

This is an assessment project and not intended for production use without significant enhancements.

---

**Built with**: Python, Django, PostgreSQL, Redis, Temporal, HTMX, Tailwind CSS, DaisyUI

**Assessment Date**: December 2024

**Total Development Time**: ~6-8 hours for core features + documentation
