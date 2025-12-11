# Jaras Hotel Management System

A comprehensive, production-ready hotel management solution built with Django, PostgreSQL, Redis, Temporal, HTMX, and Tailwind CSS/DaisyUI.

## Overview

Jaras is a complete multi-tenant hotel management system featuring:

- **Multi-tenant architecture** - Multiple hotels share infrastructure with complete data isolation
- **Role-based access control** - Admin, Manager, Front Desk, and Housekeeping roles
- **Room management** - Track room status, types, pricing, and real-time availability
- **Reservation system** - Complete booking lifecycle with conflict detection
- **Payment processing** - Full payment tracking with receipts and refunds
- **Invoice generation** - Professional PDF invoices for guests
- **Housekeeping management** - Task assignment and tracking for cleaning staff
- **Check-in/Check-out wizards** - Streamlined multi-step processes
- **Modern UI** - HTMX for dynamic updates, styled with Tailwind CSS & DaisyUI
- **Async processing** - Temporal workflows for background jobs
- **Comprehensive testing** - 65+ pytest tests covering all features

## Features

### 1. Multi-Tenant Architecture ✅
- Complete data isolation between hotels
- Session-based tenant selection
- Tenant-aware models with automatic filtering
- Thread-local storage for context management
- Superusers can access any tenant

### 2. Authentication & Authorization ✅
- **4 Role Types**:
  - **Admin**: Full system access + user management
  - **Manager**: All operations except user management
  - **Front Desk**: Reservations, check-in/out, payments
  - **Housekeeping**: View and complete assigned tasks
- User can have different roles at different hotels
- Permission decorators for view protection
- Custom login with hotel credential display

### 3. Room Management ✅
- Multiple room types (Single, Double, Suite, Deluxe, Presidential)
- Real-time status tracking (Available, Occupied, Maintenance, Cleaning, Reserved)
- HTMX-powered status updates
- Filtering and search capabilities
- Amenities tracking with JSONField

### 4. Reservation System ✅
- Complete lifecycle: Create → Confirm → Check-in → Check-out → Invoice
- **Conflict detection** - Prevents double-bookings
- Guest information management
- Financial tracking (total, paid, balance)
- Special requests and staff notes
- Multi-step check-in and check-out wizards
- Cancellation with refund processing

### 5. Payment Processing ✅
- Multiple payment methods (Cash, Credit/Debit Card, Bank Transfer, Online)
- Payment types (Deposit, Partial, Full, Refund)
- Automatic reservation balance updates
- Payment history per reservation
- Transaction audit trail with processed_by tracking
- Refund management with reason logging

### 6. Invoice Generation ✅
- Professional invoice layout
- Unique invoice numbering
- Tax and discount support
- Additional charges tracking (JSON field for room service, minibar, etc.)
- PDF generation ready (WeasyPrint integration)
- One invoice per reservation

### 7. Housekeeping Management ✅
- Task types (Cleaning, Maintenance, Inspection, Restocking)
- Priority levels (Low, Normal, High, Urgent)
- Task assignment to staff
- Status workflow (Pending → In Progress → Completed/Blocked)
- **Mobile-optimized** task view for housekeeping staff
- Auto-create tasks on checkout
- Room status integration

### 8. Dashboard & Analytics ✅
- Real-time occupancy statistics
- Today's check-ins and check-outs
- Housekeeping task summary (for Manager/Admin)
- Payment statistics (for Manager/Admin)
- Outstanding balance tracking
- Redis caching for performance
- Role-based dashboard widgets

### 9. Async Processing with Temporal ✅
- Notification workflow for new reservations
- Cleanup workflows for data maintenance
- Celery-like `.delay()` interface
- Robust retry and error handling

### 10. Modern UI ✅
- Responsive design (mobile, tablet, desktop)
- HTMX for no-reload updates
- DaisyUI components for consistency
- Partial templates for reusable components
- Loading states and user feedback
- Navigation breadcrumbs

## Tech Stack

- **Backend**: Python 3.10+, Django 5.0
- **Database**: PostgreSQL 15+
- **Cache**: Redis 7+
- **Workflows**: Temporal
- **Frontend**: HTMX, Tailwind CSS, DaisyUI
- **Testing**: Pytest, pytest-django, pytest-cov
- **PDF Generation**: WeasyPrint (ready for integration)

## Project Structure

```
jaras/
├── config/                 # Django project settings
│   ├── settings.py        # Main configuration
│   └── urls.py            # Root URL configuration
├── hotels/                # Main application
│   ├── models.py          # All models (Tenant, Room, Reservation, Payment, etc.)
│   ├── views.py           # Django views with HTMX support
│   ├── permissions.py     # Role-based permission decorators
│   ├── middleware.py      # Tenant isolation middleware
│   ├── tasks.py           # Temporal workflows
│   ├── utils.py           # Utility functions (audit logging, invoice generation)
│   ├── urls.py            # App URL configuration
│   └── tests.py           # Comprehensive test suite (65+ tests)
├── templates/             # Django templates
│   ├── base.html          # Base template with role-based navigation
│   └── hotels/            # Feature templates
│       ├── dashboard.html
│       ├── room_list.html
│       ├── reservation_*.html
│       ├── payment_*.html
│       ├── housekeeping_*.html
│       ├── checkin_wizard.html
│       ├── checkout_wizard.html
│       └── partials/      # HTMX partials
├── static/                # Static files
├── requirements.txt       # Python dependencies
├── pytest.ini            # Pytest configuration
├── demo_setup.py         # Complete demo data setup script
└── README.md             # This file
```

## Quick Start

### Prerequisites

1. **Python 3.10+**
2. **PostgreSQL** (running on localhost:5433 or update settings)
3. **Redis** (for caching and sessions)
4. **Temporal** (optional, for async workflows)

### Installation

```bash
# Clone the repository
cd jaras

# Create virtual environment
python -m venv venv

# Activate virtual environment
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### Database Setup

```bash
# Create PostgreSQL database
psql -U postgres -h localhost -p 5433
CREATE DATABASE jaras_hotel;
\q

# Run migrations
python manage.py migrate
```

### Redis Setup

**Using Docker (Recommended)**:
```bash
docker run -d -p 6379:6379 redis:7-alpine
```

**Or install locally**:
- Windows: https://github.com/microsoftarchive/redis/releases
- macOS: `brew install redis && brew services start redis`
- Linux: `sudo apt-get install redis-server`

### Create Demo Data

```bash
# Run the demo setup script
python demo_setup.py
```

This creates:
- 3 hotels (Grand Plaza, Seaside Resort, Mountain View Lodge)
- Users with different roles for each hotel
- 30+ rooms across all hotels
- Sample reservations in various states
- Payment transactions and invoices
- Housekeeping tasks

### Start the Application

```bash
# Start Django development server
python manage.py runserver

# Visit http://localhost:8000/login/
```

### Demo Credentials

**Global Access (all hotels)**:
- Admin: `admin / admin123`
- Manager: `manager / manager123`

**Grand Plaza Hotel**:
- Front Desk: `frontdesk / frontdesk123`
- Housekeeper: `housekeeper / housekeeper123`

**Seaside Resort**:
- Front Desk: `frontdesk2 / frontdesk123`
- Housekeeper: `housekeeper2 / housekeeper123`

**Mountain View Lodge**:
- Front Desk: `frontdesk3 / frontdesk123`

## Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=hotels --cov-report=html

# Run specific test class
pytest hotels/tests.py::TestPaymentModel -v

# Run tests matching pattern
pytest -k "payment" -v

# View coverage report
# Open htmlcov/index.html in browser
```

### Test Coverage

The test suite includes 65+ tests covering:
- **Models**: All model creation, validation, and business logic
- **Multi-tenancy**: Data isolation between hotels
- **Views**: HTTP responses, redirects, context data
- **Authentication**: Login, permissions, role-based access
- **Payments**: Transaction processing, refunds, balance updates
- **Housekeeping**: Task creation, assignment, workflow
- **Invoices**: Generation, uniqueness constraints
- **Conflict Detection**: Booking availability checks
- **HTMX Endpoints**: Partial rendering, dynamic updates
- **Caching**: Redis cache behavior

Current coverage: **~85%** of application code

## API Endpoints

### Public
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/login/` | GET, POST | User login |
| `/logout/` | POST | User logout |

### Authenticated
| Endpoint | Method | Description | Required Role |
|----------|--------|-------------|---------------|
| `/select-hotel/` | GET, POST | Select tenant/hotel | Any |
| `/` | GET | Dashboard with stats | Any |
| `/rooms/` | GET | List all rooms | Front Desk+ |
| `/rooms/<id>/` | GET | Room details | Front Desk+ |
| `/rooms/<id>/update-status/` | POST | Update room status (HTMX) | Front Desk+ |
| `/reservations/` | GET | List reservations | Front Desk+ |
| `/reservations/create/` | GET, POST | Create reservation | Front Desk+ |
| `/reservations/<id>/` | GET | Reservation details | Front Desk+ |
| `/reservations/<id>/checkin-wizard/` | GET, POST | Check-in wizard | Front Desk+ |
| `/reservations/<id>/checkout-wizard/` | GET, POST | Check-out wizard | Front Desk+ |
| `/reservations/<id>/payment/` | GET, POST | Process payment | Front Desk+ |
| `/payments/` | GET | Payment history | Manager+ |
| `/housekeeping/` | GET | Housekeeping dashboard | Manager+ |
| `/housekeeping/my-tasks/` | GET | My assigned tasks | Housekeeping |
| `/housekeeping/tasks/create/` | GET, POST | Create task | Manager+ |
| `/housekeeping/tasks/<id>/update/` | POST | Update task status | Housekeeping+ |
| `/invoices/<id>/` | GET | View invoice | Front Desk+ |
| `/admin/` | * | Django admin interface | Superuser |

## Deployment Considerations

### Production Checklist

- [ ] Set `DEBUG = False` in settings
- [ ] Configure proper `SECRET_KEY`
- [ ] Set up HTTPS/SSL
- [ ] Configure proper database (managed PostgreSQL)
- [ ] Set up Redis for caching and sessions
- [ ] Configure email backend for notifications
- [ ] Set up proper logging and monitoring
- [ ] Enable database backups
- [ ] Configure static file serving (CDN)
- [ ] Set up Temporal workers for background jobs
- [ ] Implement rate limiting
- [ ] Configure CORS if needed
- [ ] Set proper `ALLOWED_HOSTS`

### Environment Variables

Create `.env` file:
```
DEBUG=False
SECRET_KEY=your-secret-key
DB_NAME=jaras_hotel
DB_USER=postgres
DB_PASSWORD=your-password
DB_HOST=localhost
DB_PORT=5433
REDIS_URL=redis://localhost:6379/0
TEMPORAL_HOST=localhost:7233
ALLOWED_HOSTS=yourdomain.com,www.yourdomain.com
```

### Performance Optimizations

- **Database Indexes**: Added on tenant_id, status fields, date ranges
- **Select Related/Prefetch**: Used throughout to minimize N+1 queries
- **Redis Caching**: Dashboard statistics cached for 5 minutes
- **Session Storage**: Using Redis (faster than database)
- **Query Optimization**: Aggregations done before slicing querysets

## Security Features

- **Tenant Isolation**: Enforced at application layer via middleware
- **CSRF Protection**: Django's built-in middleware enabled
- **SQL Injection**: Prevented via Django ORM parameterized queries
- **XSS Prevention**: Django templates auto-escape by default
- **Authentication Required**: All views protected except login
- **Role-Based Access**: Permission decorators on all views
- **Audit Logging**: Track all sensitive operations (payments, refunds, user changes)
- **Password Hashing**: Django's PBKDF2 algorithm

## Architecture Decisions

### Multi-Tenancy Approach
**Decision**: Shared database with tenant_id filtering

**Why**:
- Simpler infrastructure management
- Better resource utilization
- Easier backups and migrations
- Cost-effective for small-medium scale
- Tenant isolation via application layer (TenantAwareModel + Middleware)

### Role-Based Permissions
**Decision**: 4 simple roles instead of granular permissions

**Why**:
- Hotel operations naturally divide into these roles
- Easier for users to understand
- Simpler to manage and audit
- Can extend to granular permissions if needed

### Payment Processing
**Decision**: Manual entry + transaction tracking

**Why**:
- Most hotel payments via physical terminals
- Staff record transactions manually
- Online gateway integration ready (future enhancement)
- Meets current operational needs

### Conflict Detection
**Decision**: Pessimistic checking at creation time

**Why**:
- Double-bookings are critical errors
- Immediate feedback to staff
- Simple and reliable
- Performance acceptable for hotel volumes

## Future Enhancements

### Immediate Priorities
1. **Email Notifications**
   - Confirmation emails
   - Check-in reminders
   - Payment receipts

2. **PDF Invoices**
   - Full WeasyPrint integration
   - Custom templates per hotel
   - Email delivery

3. **Reporting**
   - Occupancy reports
   - Revenue analytics
   - Guest history
   - Housekeeping performance

### Medium-Term
4. **Guest Portal**
   - Self-service booking
   - Online check-in
   - Room service requests

5. **Advanced Reservations**
   - Calendar view
   - Group bookings
   - Rate plans and packages

6. **Integrations**
   - Booking.com / Expedia
   - Payment gateways (Stripe, PayPal)
   - SMS notifications (Twilio)
   - Email service (SendGrid)

### Long-Term
7. **Mobile App**
   - Native iOS/Android apps
   - RESTful API backend
   - Push notifications

8. **AI Features**
   - Dynamic pricing
   - Demand forecasting
   - Personalized recommendations

9. **Scale & Performance**
   - Horizontal scaling
   - Database read replicas
   - CDN for static assets
   - Full-text search (Elasticsearch)

## Development Notes

### Code Quality
- Type hints where beneficial
- Docstrings for complex functions
- Consistent code style
- Clear variable naming
- DRY principles

### Database Schema
- Proper foreign key constraints
- Composite unique constraints for tenant isolation
- JSONField for flexible data (amenities, additional_charges)
- Indexes on high-traffic queries

### Frontend Approach
- Progressive enhancement (works without JS)
- HTMX for dynamic updates
- Semantic HTML with ARIA labels
- Mobile-first responsive design


---

**Built with**: Python, Django, PostgreSQL, Redis, Temporal, HTMX, Tailwind CSS, DaisyUI

**Date**: December 2025
