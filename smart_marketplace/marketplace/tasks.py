from celery import shared_task
from django.core.mail import send_mail
from django.conf import settings
from django.utils import timezone
from django.db.models import Sum, Count
import logging

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def send_order_confirmation_email(self, order_id):
    """Task 1: Send order confirmation email after purchase."""
    try:
        from .models import Order
        order = Order.objects.select_related('customer').prefetch_related('items__product').get(id=order_id)

        items_text = '\n'.join([
            f"  - {item.product.name if item.product else 'N/A'} x{item.quantity} @ ${item.price_at_purchase}"
            for item in order.items.all()
        ])

        message = f"""
Hello {order.customer.first_name or order.customer.email},

Your order #{order.id} has been placed successfully! 🎉

Order Details:
{items_text}

Total: ${order.total_price}
Status: {order.get_status_display()}

Thank you for shopping with Smart Marketplace!
        """.strip()

        send_mail(
            subject=f'Order Confirmation – Order #{order.id}',
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[order.customer.email],
            fail_silently=False,
        )
        logger.info(f'Order confirmation email sent for order #{order_id}')
        return f'Email sent for order #{order_id}'

    except Exception as exc:
        logger.error(f'Failed to send email for order #{order_id}: {exc}')
        raise self.retry(exc=exc)


@shared_task
def update_product_stock_status(product_id):
    """Task 2: Update product status based on stock level."""
    from .models import Product
    try:
        product = Product.objects.get(id=product_id)
        old_status = product.status
        product.save()  # save() triggers status logic in model
        logger.info(
            f'Product #{product_id} status: {old_status} → {product.status}'
        )
        return f'Product #{product_id} status updated to {product.status}'
    except Product.DoesNotExist:
        logger.warning(f'Product #{product_id} not found')
        return f'Product #{product_id} not found'


@shared_task
def compute_daily_statistics():
    """Task 3: Periodic task – compute and store daily order statistics."""
    from .models import Order, DailyStatistics

    today = timezone.now().date()

    result = Order.objects.filter(
        created_at__date=today,
        status=Order.Status.COMPLETED,
    ).aggregate(
        total_orders=Count('id'),
        total_revenue=Sum('total_price'),
    )

    total_orders = result['total_orders'] or 0
    total_revenue = result['total_revenue'] or 0

    stats, created = DailyStatistics.objects.update_or_create(
        date=today,
        defaults={
            'total_orders': total_orders,
            'total_revenue': total_revenue,
        }
    )

    action = 'Created' if created else 'Updated'
    logger.info(f'{action} stats for {today}: {total_orders} orders / ${total_revenue}')
    return f'{action} stats for {today}: orders={total_orders}, revenue={total_revenue}'
