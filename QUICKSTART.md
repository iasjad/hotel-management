# Quick Start Guide - Jaras Hotel Management

This guide will get you up and running in under 10 minutes.

## Prerequisites Check

Before starting, make sure you have:
- ✅ Python 3.10+ installed
- ✅ PostgreSQL running on localhost:5433
- ✅ Redis (we'll set this up if not installed)
- ✅ Temporal (we'll set this up if not installed)

## 1. Install Python Dependencies (2 minutes)

```bash
# Install all required packages
pip install -r requirements.txt
```

## 2. Set up Redis (1 minute)

**Option A: Docker (Recommended)**
```bash
docker run -d -p 6379:6379 --name redis redis:7-alpine
```

**Option B: Windows Installation**
Download and install from: https://github.com/microsoftarchive/redis/releases

## 3. Set up Temporal (2 minutes)

**Option A: Docker (Recommended)**
```bash
# Quick Temporal setup
docker run -d -p 7233:7233 -p 8233:8233 temporalio/auto-setup:latest
```

**Option B: Temporal CLI**
```bash
# Install Temporal CLI
# On Windows: Download from https://github.com/temporalio/cli/releases

# Start dev server
temporal server start-dev
```

## 4. Set up Database (1 minute)

The database password has been updated in .env. Now create the database:

```bash
# Using psql
psql -U postgres -h localhost -p 5433

# In psql console:
CREATE DATABASE jaras_hotel;
\q
```

Or create it through pgAdmin or your preferred PostgreSQL client.

## 5. Run Migrations (30 seconds)

```bash
python manage.py makemigrations
python manage.py migrate
```

## 6. Create Demo Data (30 seconds)

```bash
python setup_demo_data.py
```

This creates:
- 2 hotel tenants (Grand Plaza Hotel & Seaside Resort)
- Multiple rooms with different types
- Sample reservations

## 7. Start the Application (30 seconds)

**Terminal 1: Django Server**
```bash
python manage.py runserver
```

**Terminal 2: Temporal Worker (Optional for notifications)**
```bash
python -m hotels.tasks
```

## 8. Access the Application

1. Visit: http://localhost:8000/select-hotel/
2. Choose "Grand Plaza Hotel" or "Seaside Resort"
3. Explore the dashboard, rooms, and reservations!

## Optional: Create Admin User

For admin panel access:
```bash
python manage.py createsuperuser
```

Then visit: http://localhost:8000/admin/

## Testing the Application

```bash
# Run tests
pytest

# Run with coverage
pytest --cov=hotels --cov-report=html
```

## Common Issues & Solutions

### Issue: Cannot connect to PostgreSQL
**Solution**: Check that PostgreSQL is running on port 5433:
```bash
# Check PostgreSQL status
# Windows: Check Services (services.msc)
# Linux/Mac: sudo systemctl status postgresql
```

### Issue: Cannot connect to Redis
**Solution**: Check if Redis is running:
```bash
# Test Redis connection
redis-cli ping
# Should return: PONG
```

### Issue: Temporal connection error
**Solution**: Make sure Temporal server is running:
```bash
# Check if Temporal is accessible
curl http://localhost:7233
```

### Issue: Import errors
**Solution**: Make sure virtual environment is activated and dependencies are installed:
```bash
pip install -r requirements.txt
```

## What to Try

Once the system is running:

1. **Dashboard**: View real-time occupancy stats
2. **Rooms**: Browse rooms, filter by status/type, update room status
3. **Create Reservation**: Book a room for a guest
4. **Check-in/Check-out**: Process guest arrivals and departures
5. **Switch Hotels**: Try the multi-tenant feature by switching between hotels

## Architecture Highlights

- **Multi-tenant**: Each hotel is completely isolated
- **HTMX**: Notice how actions update without page reloads
- **Redis**: Dashboard stats are cached for performance
- **Temporal**: Notifications are processed asynchronously

## Next Steps

See the full [README.md](README.md) for:
- Detailed architecture decisions
- Complete API documentation
- Testing strategy
- Production deployment considerations
- Roadmap for future enhancements

## Need Help?

Check the main README.md or contact the assessment coordinator.

---

**You should now have a fully functional hotel management system running locally!**
