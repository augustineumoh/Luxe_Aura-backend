# orders/views.py (corrected)
import json
import logging
import uuid
from datetime import timedelta

from django.http import JsonResponse, HttpRequest
from django.views.decorators.csrf import csrf_exempt
from django.db import transaction as db_transaction
from django.utils import timezone

from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response

from cart.models import CartItem, Product
from accounts.models import Address
from .models import Order, OrderItem, Transaction
from .serializer import OrderSerializer, CheckoutSerializer, TransactionSerializer
from .payment_service import PaystackService, settings, Decimal

from django.db.models import Sum, Count, Avg, F, Q
from django.db.models.functions import TruncDate
from rest_framework.permissions import AllowAny
import socket

logger = logging.getLogger(__name__)


class OrderViewSet(viewsets.ModelViewSet):
    """
    Authenticated endpoints for orders (list, retrieve, checkout etc).
    """
    serializer_class = OrderSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if self.request.user.is_staff:
            return Order.objects.all()
        return Order.objects.filter(user=self.request.user)

    def get_serializer_context(self):
        """Pass request context to serializer"""
        context = super().get_serializer_context()
        context['request'] = self.request
        return context

    def _safe_product_image_url(self, product, request: HttpRequest) -> str:
        """
        Return an absolute URL for product.image when available, otherwise empty string.
        """
        try:
            img_field = getattr(product, "image", None)
            if not img_field:
                return ""
            name = getattr(img_field, "name", None)
            if not name:
                return ""
            try:
                rel_url = img_field.url
            except (ValueError, Exception):
                return ""
            return request.build_absolute_uri(rel_url)
        except Exception as exc:
            logger.debug("safe_product_image_url error for product %s: %s", getattr(product, "id", None), exc)
            return ""

    @action(detail=False, methods=["post"])
    def checkout(self, request):
        """Create order from cart and initialize payment"""
        serializer = CheckoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        # Get user's cart items
        cart_items = CartItem.objects.filter(user=request.user).select_related("product")

        if not cart_items.exists():
            return Response({"error": "Cart is empty"}, status=status.HTTP_400_BAD_REQUEST)

        # Get shipping address
        try:
            shipping_address = Address.objects.get(
                id=serializer.validated_data["shipping_address_id"], user=request.user
            )
        except Address.DoesNotExist:
            return Response({"error": "Invalid shipping address"}, status=status.HTTP_400_BAD_REQUEST)

        # Calculate totals
        subtotal = sum(item.total_price for item in cart_items)
        shipping_cost = Decimal("5000.00")
        tax = subtotal * Decimal("0.075")
        total = subtotal + shipping_cost + tax

        # Create order with transaction
        with db_transaction.atomic():
            order = Order.objects.create(
                user=request.user,
                subtotal=subtotal,
                shipping_cost=shipping_cost,
                tax=tax,
                total=total,
                shipping_address=shipping_address,
                notes=serializer.validated_data.get("notes", ""),
            )

            # Create order items and reduce stock
            for cart_item in cart_items:
                product = cart_item.product
                if product.stock < cart_item.quantity:
                    return Response(
                        {"error": f"Insufficient stock for {product.name}"},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                product_image_url = self._safe_product_image_url(product, request)

                item_kwargs = {
                    "order": order,
                    "product": product,
                    "quantity": cart_item.quantity,
                    "price": product.price,
                }

                if hasattr(OrderItem, "product_image"):
                    item_kwargs["product_image"] = product_image_url

                OrderItem.objects.create(**item_kwargs)

                # Reduce stock
                product.stock -= cart_item.quantity
                product.save()

            # TRY to initialize Paystack payment with error handling
            try:
                paystack = PaystackService()
                reference = f"PAY-{order.order_number}-{uuid.uuid4().hex[:6].upper()}"
                callback_url = f"{settings.FRONTEND_URL.rstrip('/')}/orderSuccess"

                payment_response = paystack.initialize_transaction(
                    email=request.user.email,
                    amount=float(total),
                    reference=reference,
                    callback_url=callback_url,
                    metadata={
                        "order_id": order.id,
                        "order_number": order.order_number,
                        "customer_name": f"{request.user.first_name} {request.user.last_name}",
                    },
                )

                if payment_response.get("status"):
                    order.paystack_reference = reference
                    order.save()

                    Transaction.objects.create(order=order, reference=reference, amount=total, status="pending")

                    # Clear cart
                    cart_items.delete()

                    return Response(
                        {
                            "order": OrderSerializer(order, context={'request': request}).data,
                            "payment": {
                                "authorization_url": payment_response["data"]["authorization_url"],
                                "access_code": payment_response["data"]["access_code"],
                                "reference": reference,
                            },
                        }
                    )
                else:
                    logger.error("Paystack initialization failed: %s", payment_response)
                    return Response({"error": "Failed to initialize payment"}, status=status.HTTP_400_BAD_REQUEST)

            except (socket.gaierror, ConnectionError, Exception) as e:
                # Log the error but allow the order to be created
                logger.error("Paystack connection error: %s. Order created but payment failed.", str(e))
                
                # Return response with manual payment option
                return Response(
                    {
                        "error": "Payment gateway unavailable. Your order has been created.",
                        "order": OrderSerializer(order, context={'request': request}).data,
                        "message": "Please contact support to complete your payment.",
                        "order_number": order.order_number,
                        "manual_payment": True
                    },
                    status=status.HTTP_503_SERVICE_UNAVAILABLE
                )


# Plain Django view for Paystack redirect/callback
@csrf_exempt
def verify_payment_callback(request: HttpRequest):
    """
    Public server-side verification endpoint (plain Django view).
    """
    try:
        # Read reference
        if request.method == "GET":
            reference = request.GET.get("reference") or request.GET.get("trxref")
        else:
            try:
                body = json.loads(request.body.decode() or "{}")
            except Exception:
                body = request.POST.dict() if request.POST else {}
            reference = body.get("reference") or body.get("trxref") or body.get("trxRef")

        if not reference:
            return JsonResponse({"status": "error", "message": "Reference is required"}, status=400)

        logger.info("verify_payment_callback called for reference=%s", reference)

        paystack = PaystackService()
        try:
            verification = paystack.verify_transaction(reference)
        except Exception as exc:
            logger.exception("Paystack verify_transaction failed for %s", reference)
            return JsonResponse({"status": "error", "message": "Verification request failed", "detail": str(exc)}, status=502)

        ok = isinstance(verification, dict) and verification.get("status")
        data = verification.get("data", {}) if isinstance(verification, dict) else {}

        if ok and data.get("status") == "success":
            # find order by paystack_reference first, then metadata fallback
            order = None
            try:
                order = Order.objects.get(paystack_reference=reference)
            except Order.DoesNotExist:
                metadata = data.get("metadata") or {}
                order_id = metadata.get("order_id") or metadata.get("order_number")
                if order_id:
                    try:
                        if isinstance(order_id, int):
                            order = Order.objects.get(id=order_id)
                        else:
                            order = Order.objects.get(order_number=str(order_id))
                    except Order.DoesNotExist:
                        order = None

            if order:
                with db_transaction.atomic():
                    order.payment_status = "paid"
                    order.status = "processing"
                    order.transaction_id = data.get("id") or order.transaction_id
                    order.save()

                    transaction_obj, created = Transaction.objects.get_or_create(
                        reference=reference,
                        defaults={
                            "order": order,
                            "amount": getattr(order, "total", 0),
                            "status": "success",
                            "gateway_response": data,
                        },
                    )
                    if not created:
                        transaction_obj.status = "success"
                        transaction_obj.gateway_response = data
                        transaction_obj.save()

                logger.info("Order %s marked paid via verify_payment_callback", order.order_number)
                return JsonResponse({
                    "status": "success", 
                    "message": "Payment verified successfully", 
                    "order": OrderSerializer(order).data
                })
            else:
                logger.warning("Paystack success for %s but no order found", reference)
                return JsonResponse({"status": "error", "message": "Payment verified but order not found"}, status=404)
        else:
            msg = None
            if isinstance(verification, dict):
                msg = verification.get("message") or verification.get("data", {}).get("gateway_response") or "Payment verification failed"
            else:
                msg = "Payment verification failed"
            logger.warning("Paystack verification failed or status != success for %s: %s", reference, msg)
            return JsonResponse({"status": "error", "message": msg}, status=400)
    except Exception as exc:
        logger.exception("verify_payment_callback unexpected error: %s", exc)
        return JsonResponse({"status": "error", "message": "Internal server error"}, status=500)


# Webhook remains a DRF view
@api_view(["POST"])
@permission_classes([AllowAny])
def paystack_webhook(request):
    """Handle Paystack webhook notifications"""
    import hmac
    import hashlib

    paystack_signature = request.headers.get("X-Paystack-Signature")
    computed_signature = hmac.new(
        settings.PAYSTACK_WEBHOOK_SECRET.encode("utf-8"), 
        request.body, 
        hashlib.sha512
    ).hexdigest()

    if paystack_signature != computed_signature:
        return Response({"error": "Invalid signature"}, status=status.HTTP_400_BAD_REQUEST)

    event = request.data.get("event")
    data = request.data.get("data")

    if event == "charge.success":
        reference = data.get("reference")
        try:
            order = Order.objects.get(paystack_reference=reference)
            if order.payment_status != "paid":
                order.payment_status = "paid"
                order.status = "processing"
                order.save()
                Transaction.objects.update_or_create(
                    reference=reference,
                    defaults={
                        "order": order,
                        "amount": data.get("amount") / 100 if data.get("amount") else getattr(order, "total", 0),
                        "status": "success",
                        "gateway_response": data,
                    },
                )
        except Order.DoesNotExist:
            pass

    return Response({"status": "success"})


# Analytics / Admin helpers
@api_view(["GET"])
@permission_classes([permissions.IsAdminUser])
def sales_report(request):
    """Generate sales report"""
    days = int(request.GET.get("days", 30))
    start_date = timezone.now() - timedelta(days=days)

    total_sales = Order.objects.filter(
        payment_status="paid", 
        created_at__gte=start_date
    ).aggregate(
        total_revenue=Sum("total"), 
        total_orders=Count("id"), 
        average_order_value=Avg("total")
    )

    daily_sales = (
        Order.objects.filter(payment_status="paid", created_at__gte=start_date)
        .annotate(date=TruncDate("created_at"))
        .values("date")
        .annotate(revenue=Sum("total"), orders=Count("id"))
        .order_by("date")
    )

    top_products = (
        OrderItem.objects.filter(order__payment_status="paid", order__created_at__gte=start_date)
        .values("product__name")
        .annotate(quantity_sold=Sum("quantity"), revenue=Sum("subtotal"))
        .order_by("-revenue")[:10]
    )

    category_sales = (
        OrderItem.objects.filter(order__payment_status="paid", order__created_at__gte=start_date)
        .values("product__category")
        .annotate(revenue=Sum("subtotal"), quantity=Sum("quantity"))
    )

    return Response(
        {
            "period": f"Last {days} days",
            "summary": total_sales,
            "daily_sales": list(daily_sales),
            "top_products": list(top_products),
            "category_sales": list(category_sales),
        }
    )


@api_view(["GET"])
@permission_classes([permissions.IsAdminUser])
def customer_insights(request):
    """Customer behavior analytics"""
    from accounts.models import User

    thirty_days_ago = timezone.now() - timedelta(days=30)
    
    top_customers = (
        Order.objects.filter(payment_status="paid")
        .values("user__email", "user__first_name", "user__last_name")
        .annotate(
            total_spent=Sum("total"), 
            order_count=Count("id"), 
            average_order=Avg("total")
        )
        .order_by("-total_spent")[:10]
    )

    new_customers = User.objects.filter(date_joined__gte=thirty_days_ago).count()

    returning_customers = (
        Order.objects.filter(created_at__gte=thirty_days_ago, payment_status="paid")
        .values("user")
        .annotate(order_count=Count("id"))
        .filter(order_count__gt=1)
        .count()
    )

    avg_lifetime_value = Order.objects.filter(payment_status="paid").values("user").annotate(
        ltv=Sum("total")
    ).aggregate(Avg("ltv"))

    return Response(
        {
            "top_customers": list(top_customers),
            "new_customers_last_30_days": new_customers,
            "returning_customers_last_30_days": returning_customers,
            "average_lifetime_value": avg_lifetime_value["ltv__avg"],
        }
    )


@api_view(["GET"])
@permission_classes([permissions.IsAdminUser])
def inventory_performance(request):
    """Inventory performance metrics"""
    thirty_days_ago = timezone.now() - timedelta(days=30)

    low_stock = Product.objects.filter(
        stock__lte=F("low_stock_threshold"), 
        status="active"
    ).count()
    
    out_of_stock = Product.objects.filter(stock=0, status="active").count()

    best_sellers = (
        OrderItem.objects.filter(order__payment_status="paid")
        .values("product__name", "product__category")
        .annotate(units_sold=Sum("quantity"), revenue=Sum("subtotal"))
        .order_by("-units_sold")[:10]
    )

    slow_movers = (
        Product.objects.filter(status="active")
        .annotate(
            recent_sales=Count(
                "orderitem", 
                filter=Q(orderitem__order__created_at__gte=thirty_days_ago)
            )
        )
        .filter(recent_sales__lt=5)
        .order_by("recent_sales")[:10]
    )

    total_inventory_value = Product.objects.filter(status="active").aggregate(
        total_value=Sum(F("price") * F("stock"))
    )

    return Response(
        {
            "low_stock_count": low_stock,
            "out_of_stock_count": out_of_stock,
            "best_sellers": list(best_sellers),
            "slow_movers": [
                {
                    "name": p.name, 
                    "stock": p.stock, 
                    "recent_sales": p.recent_sales
                } 
                for p in slow_movers
            ],
            "total_inventory_value": total_inventory_value["total_value"],
        }
    )


@api_view(["GET"])
@permission_classes([permissions.IsAdminUser])
def dashboard_stats(request):
    """Overall dashboard statistics"""
    today = timezone.now().date()
    this_month_start = today.replace(day=1)
    last_month_start = (this_month_start - timedelta(days=1)).replace(day=1)

    today_orders = Order.objects.filter(
        created_at__date=today, 
        payment_status="paid"
    ).aggregate(
        revenue=Sum("total"), 
        count=Count("id")
    )

    this_month_stats = Order.objects.filter(
        created_at__date__gte=this_month_start, 
        payment_status="paid"
    ).aggregate(
        revenue=Sum("total"), 
        count=Count("id")
    )

    last_month_stats = Order.objects.filter(
        created_at__date__gte=last_month_start, 
        created_at__date__lt=this_month_start, 
        payment_status="paid"
    ).aggregate(
        revenue=Sum("total"), 
        count=Count("id")
    )

    return Response({
        "today": today_orders, 
        "this_month": this_month_stats, 
        "last_month": last_month_stats
    })