"""
Utility functions for the hotel management system.
"""
from .models import AuditLog, AuditAction


def log_audit(request, action, content_type, object_id, object_repr, changes=None):
    """
    Log an audit entry for tracking sensitive operations.

    Args:
        request: Django request object (contains user and meta info)
        action: AuditAction choice (e.g., AuditAction.CREATE)
        content_type: String type of object (e.g., 'reservation', 'payment')
        object_id: ID of the object
        object_repr: String representation of the object
        changes: Dict of changes (optional)

    Example:
        log_audit(
            request,
            AuditAction.PAYMENT,
            'payment',
            payment.id,
            str(payment),
            {'amount': 100.00, 'method': 'CASH'}
        )
    """
    if not request.tenant or not request.user.is_authenticated:
        return None

    # Get IP address
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip_address = x_forwarded_for.split(',')[0]
    else:
        ip_address = request.META.get('REMOTE_ADDR')

    # Get user agent
    user_agent = request.META.get('HTTP_USER_AGENT', '')[:255]

    audit_log = AuditLog.objects.create(
        tenant=request.tenant,
        user=request.user,
        action=action,
        content_type=content_type,
        object_id=object_id,
        object_repr=object_repr,
        changes=changes or {},
        ip_address=ip_address,
        user_agent=user_agent
    )

    return audit_log


def generate_invoice_number(tenant):
    """
    Generate a unique invoice number for a tenant.

    Format: INV-{TENANT_SLUG}-{YEAR}{MONTH}{DAY}-{SEQUENCE}
    Example: INV-GRANDPLAZA-20250112-001
    """
    from django.utils import timezone
    from .models import Invoice

    now = timezone.now()
    date_str = now.strftime('%Y%m%d')
    prefix = f"INV-{tenant.slug.upper()}-{date_str}"

    # Get last invoice with this prefix
    last_invoice = Invoice.objects.filter(
        tenant=tenant,
        invoice_number__startswith=prefix
    ).order_by('-invoice_number').first()

    if last_invoice:
        # Extract sequence number and increment
        last_seq = int(last_invoice.invoice_number.split('-')[-1])
        sequence = last_seq + 1
    else:
        sequence = 1

    invoice_number = f"{prefix}-{sequence:03d}"
    return invoice_number


def get_client_ip(request):
    """
    Get the client's IP address from the request.

    Returns:
        str: IP address of the client
    """
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0]
    else:
        ip = request.META.get('REMOTE_ADDR')
    return ip
