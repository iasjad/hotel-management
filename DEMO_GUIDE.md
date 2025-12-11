# Jaras Hotel Management System - Demo Guide

## Quick Setup

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run migrations
python manage.py migrate

# 3. Create demo data
python demo_setup.py

# 4. Start server
python manage.py runserver

# 5. Open browser
http://localhost:8000/login/
```

## Demo Credentials

### Global Access (All Hotels)
- **Admin**: `admin / admin123` - Full system access
- **Manager**: `manager / manager123` - Operations + housekeeping

### Grand Plaza Hotel
- **Front Desk**: `frontdesk / frontdesk123` - Reservations, check-in/out, payments
- **Housekeeper**: `housekeeper / housekeeper123` - Task management

### Seaside Resort & Spa
- **Front Desk**: `frontdesk2 / frontdesk123`
- **Housekeeper**: `housekeeper2 / housekeeper123`

### Mountain View Lodge
- **Front Desk**: `frontdesk3 / frontdesk123`

## Feature Walkthroughs

### 1. Multi-Tenant Isolation

**What to demonstrate**: Hotels are completely isolated from each other

**Steps**:
1. Login as `admin / admin123`
2. Select "Grand Plaza Hotel"
3. Note the rooms and reservations
4. Click "Switch Hotel" in user menu
5. Select "Seaside Resort"
6. Observe completely different rooms and data
7. Try same with different users (frontdesk vs frontdesk2)

**Key Points**:
- Same user can access multiple hotels
- Data is completely isolated by tenant
- Each hotel has its own rooms, reservations, payments

---

### 2. Role-Based Access Control

**What to demonstrate**: Different roles see different features

**Steps**:
1. Login as `admin / admin123` → Select any hotel
   - See all features: Dashboard, Rooms, Reservations, Housekeeping, Payments
   - Access user management (future)

2. Logout → Login as `frontdesk / frontdesk123`
   - See: Dashboard, Rooms, Reservations
   - Can create reservations and process payments
   - Cannot access Housekeeping or Payments list

3. Logout → Login as `housekeeper / housekeeper123`
   - See only: Dashboard with "My Tasks"
   - Can view and complete assigned tasks
   - Cannot create reservations or access payments

**Key Points**:
- Navigation adapts to user role
- Permission decorators protect views
- Housekeeping staff have simplified, mobile-friendly interface

---

### 3. Complete Reservation Lifecycle

**What to demonstrate**: Full booking workflow from creation to checkout

**Login as**: `frontdesk / frontdesk123` → Grand Plaza Hotel

**Steps**:

#### A. Create Reservation
1. Click "New Reservation" button
2. Fill form:
   - Room: Pick any available room
   - Guest: "Demo Guest" / "demo@test.com" / "+1-555-9999"
   - Check-in: Tomorrow
   - Check-out: 3 days later
   - Guests: 2
3. Submit → See conflict detection in action (try overlapping dates)
4. Create successfully

#### B. Process Payment
1. Go to reservation detail
2. Click "Process Payment"
3. Enter amount, select method (Credit Card)
4. Submit → See balance update in real-time

#### C. Check-In (next day simulation)
1. Edit reservation check-in date to today in admin
2. Go to reservation detail
3. Click "Check In"
4. Follow wizard:
   - Step 1: Verify guest details
   - Step 2: Collect remaining payment if any
   - Step 3: Complete → Room status changes to OCCUPIED

#### D. Check-Out
1. Click "Check Out"
2. Follow wizard:
   - Step 1: Review charges
   - Step 2: Generate invoice
   - Step 3: Complete → Room status to CLEANING
   - Housekeeping task auto-created

**Key Points**:
- Real-time validation (dates, capacity)
- Payment tracking with balance calculation
- Room status updates automatically
- Tasks auto-generated for housekeeping

---

### 4. Payment Processing & Invoicing

**What to demonstrate**: Complete payment tracking

**Login as**: `manager / manager123` → Grand Plaza Hotel

**Steps**:

1. Dashboard → Check "Recent Payments" widget
2. Click "Payments" in quick actions
3. View payment list with:
   - Total received
   - Total refunded
   - Net total
4. Filter by status, type, date range
5. Find a checked-out reservation
6. View its invoice by clicking on reservation
7. See professional invoice with:
   - Invoice number
   - Itemized charges
   - Tax calculation
   - Payment history

**Key Points**:
- All payments tracked with audit trail
- Refunds supported with reason logging
- Invoices auto-generated on checkout
- Financial reports ready for analysis

---

### 5. Housekeeping Management

**What to demonstrate**: Task assignment and tracking

**Login as**: `manager / manager123` → Grand Plaza Hotel

**Steps**:

1. Click "Housekeeping" on dashboard
2. View housekeeping dashboard:
   - Pending tasks: 2
   - In progress: 1
   - Completed today: 1
   - Rooms cleaning: varies
3. Click "Create Task"
4. Create new task:
   - Room: Pick any
   - Type: Cleaning
   - Priority: High
   - Assign to: Select housekeeper
   - Description: "Extra cleaning needed"
5. Submit → Task appears in pending list

**Now switch to housekeeper view**:

6. Logout → Login as `housekeeper / housekeeper123`
7. Go to "My Tasks" (automatically shown)
8. View mobile-optimized task cards
9. Click "Start Task" on any pending task
   - Status changes to "In Progress"
   - Timer starts
10. Click "Complete Task"
    - Status changes to "Completed"
    - Room status updates if applicable

**Key Points**:
- Tasks automatically created on checkout
- Mobile-friendly interface for staff
- Real-time status tracking
- Room status integration

---

### 6. Conflict Detection

**What to demonstrate**: System prevents double-bookings

**Login as**: `frontdesk / frontdesk123` → Grand Plaza Hotel

**Steps**:

1. Note an existing confirmed reservation (e.g., Emily Johnson)
2. Try to create new reservation:
   - Same room as existing reservation
   - Overlapping dates
3. System shows error: "Room not available for selected dates"
4. Try adjacent dates (same-day checkout/checkin) → Should work
5. Try different room with same dates → Should work

**Key Points**:
- Real-time availability checking
- Prevents costly double-booking errors
- Adjacent reservations (same-day) allowed
- Conflict logic handles all edge cases

---

### 7. Dashboard Analytics

**What to demonstrate**: Real-time metrics for decision making

**Login as**: `admin / admin123` → Grand Plaza Hotel

**Steps**:

1. View dashboard main stats:
   - Total rooms: 24
   - Available rooms: varies
   - Occupied: varies
   - Active bookings: varies

2. For Manager/Admin, see additional stats:
   - Pending tasks: count
   - In progress tasks: count
   - Completed today: count
   - Outstanding balance: $amount

3. View activity widgets:
   - Today's check-ins table
   - Today's check-outs table
   - Urgent tasks (Manager/Admin only)
   - Recent payments (Manager/Admin only)

4. Switch hotels → Dashboard updates instantly

**Key Points**:
- Role-based dashboard widgets
- Redis caching for performance
- Real-time data from database
- Quick actions based on role

---

## Testing the System

### Run Tests

```bash
# All tests
pytest

# With coverage
pytest --cov=hotels --cov-report=html

# Specific test class
pytest hotels/tests.py::TestPaymentModel -v

# View coverage
# Open htmlcov/index.html
```

### Test Coverage Highlights

- ✅ **65+ comprehensive tests**
- ✅ **~85% code coverage**
- ✅ All new features tested (auth, payments, housekeeping, invoices)
- ✅ Multi-tenancy isolation verified
- ✅ Permission system validated
- ✅ Conflict detection edge cases covered

### Key Test Classes

```python
# Authentication & Permissions
TestUserProfile - User profiles across tenants
TestAuthenticationViews - Login, permissions

# Payment System
TestPaymentModel - Transactions, refunds
TestPaymentViews - Payment processing

# Housekeeping
TestHousekeepingTask - Task workflows
TestHousekeepingViews - Task management

# Invoices
TestInvoiceModel - Invoice generation

# Conflict Detection
TestReservationConflictDetection - Booking conflicts
```

---

## Common Demo Scenarios

### Scenario 1: Daily Reception Workflow
**Role**: Front Desk

1. Check dashboard for today's arrivals
2. Process check-in for guest
3. Collect deposit payment
4. At end of day: Check out departing guest
5. Collect final payment
6. Generate invoice

### Scenario 2: Housekeeping Day
**Role**: Housekeeper

1. View "My Tasks" on mobile
2. Start first task (urgent cleaning)
3. Complete task when done
4. Move to next task
5. Report maintenance issue if needed

### Scenario 3: Manager Overview
**Role**: Manager

1. Review dashboard metrics
2. Check outstanding payments
3. Monitor housekeeping progress
4. Create urgent task for problem room
5. Review payment history

### Scenario 4: Multi-Hotel Management
**Role**: Admin

1. Login and view Grand Plaza stats
2. Switch to Seaside Resort
3. Compare performance across hotels
4. Create users for new hotel (future)
5. Manage system-wide settings

---

## Feature Highlights for Demo

### Most Impressive Features

1. **Multi-Tenancy**: Show same user accessing different hotels with isolated data
2. **Role-Based UI**: Show how navigation changes for different roles
3. **Payment Tracking**: Show full payment history and refund processing
4. **Conflict Detection**: Try to create overlapping reservation
5. **Housekeeping Mobile**: Show mobile-optimized task view
6. **Real-Time Updates**: Show HTMX updates without page reload
7. **Check-In/Out Wizards**: Show multi-step guided process
8. **Auto-Task Creation**: Show task auto-created after checkout

### Technical Highlights

- Multi-tenant architecture with data isolation
- Role-based permissions with decorators
- HTMX for dynamic updates (no full page reloads)
- Redis caching for dashboard performance
- Comprehensive test coverage (65+ tests)
- Clean code with proper separation of concerns

---

## Troubleshooting

### Issue: No data showing
**Solution**: Run `python demo_setup.py` again

### Issue: Login not working
**Solution**: Check credentials match demo accounts above

### Issue: Permission denied
**Solution**: Verify user has correct role for tenant

### Issue: Database errors
**Solution**: Run `python manage.py migrate`

### Issue: Tests failing
**Solution**:
```bash
# Clear test database
python manage.py flush --no-input
# Re-run tests
pytest
```

---

## Next Steps After Demo

1. **Explore Code**:
   - `hotels/models.py` - All models
   - `hotels/views.py` - Business logic
   - `hotels/permissions.py` - Role decorators
   - `templates/hotels/` - All templates

2. **Read Documentation**:
   - `README.md` - Full documentation
   - `hotels/tests.py` - Test examples

3. **Extend Features**:
   - Add email notifications
   - Implement PDF invoice generation
   - Create reporting module
   - Build guest portal

---

**Enjoy exploring the Jaras Hotel Management System!**

For questions or issues, refer to README.md or check the code comments.
