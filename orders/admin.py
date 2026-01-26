# orders/admin.py

from django.contrib import admin
from django.db.models import Sum, Count, Avg, F
from django.utils.html import format_html
from django.urls import path
from django.shortcuts import render
from django.utils import timezone
from datetime import timedelta
from decimal import Decimal
import csv
from django.http import HttpResponse

from .models import Order, OrderItem, Transaction
from cart.models import Product


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ('product', 'quantity', 'price', 'subtotal')
    can_delete = False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        'order_number', 
        'user_email', 
        'status_badge', 
        'payment_status_badge', 
        'total_formatted', 
        'created_at_formatted'
    )
    list_filter = ('status', 'payment_status', 'created_at', 'payment_method')
    search_fields = ('order_number', 'user__email', 'user__first_name', 'user__last_name', 'paystack_reference')
    readonly_fields = ('order_number', 'created_at', 'updated_at', 'paystack_reference', 'transaction_id')
    date_hierarchy = 'created_at'
    inlines = [OrderItemInline]
    actions = ['mark_as_processing', 'mark_as_shipped', 'mark_as_delivered', 'export_to_csv']
    
    fieldsets = (
        ('Order Information', {
            'fields': ('order_number', 'user', 'status', 'payment_status')
        }),
        ('Pricing', {
            'fields': ('subtotal', 'shipping_cost', 'tax', 'total')
        }),
        ('Payment Details', {
            'fields': ('payment_method', 'paystack_reference', 'transaction_id')
        }),
        ('Shipping', {
            'fields': ('shipping_address', 'notes')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at', 'completed_at'),
            'classes': ('collapse',)
        }),
    )
    
    def user_email(self, obj):
        return obj.user.email
    user_email.short_description = 'Customer Email'
    
    def status_badge(self, obj):
        colors = {
            'pending': '#fbbf24',
            'processing': '#3b82f6',
            'shipped': '#8b5cf6',
            'delivered': '#10b981',
            'cancelled': '#ef4444',
        }
        return format_html(
            '<span style="background-color: {}; color: white; padding: 3px 10px; border-radius: 5px; font-weight: bold;">{}</span>',
            colors.get(obj.status, '#6b7280'),
            obj.get_status_display()
        )
    status_badge.short_description = 'Status'
    
    def payment_status_badge(self, obj):
        colors = {
            'pending': '#fbbf24',
            'paid': '#10b981',
            'failed': '#ef4444',
            'refunded': '#6b7280',
        }
        return format_html(
            '<span style="background-color: {}; color: white; padding: 3px 10px; border-radius: 5px; font-weight: bold;">{}</span>',
            colors.get(obj.payment_status, '#6b7280'),
            obj.get_payment_status_display()
        )
    payment_status_badge.short_description = 'Payment'
    
    def total_formatted(self, obj):
        formatted_total = '{:,.2f}'.format(float(obj.total))
        return format_html('₦{}', formatted_total)
    total_formatted.short_description = 'Total'
    total_formatted.admin_order_field = 'total'
    
    def created_at_formatted(self, obj):
        return obj.created_at.strftime('%b %d, %Y %I:%M %p')
    created_at_formatted.short_description = 'Created'
    created_at_formatted.admin_order_field = 'created_at'
    
    # Custom Actions
    @admin.action(description='Mark selected orders as Processing')
    def mark_as_processing(self, request, queryset):
        updated = queryset.update(status='processing')
        self.message_user(request, f'{updated} orders marked as Processing.')
    
    @admin.action(description='Mark selected orders as Shipped')
    def mark_as_shipped(self, request, queryset):
        updated = queryset.update(status='shipped')
        self.message_user(request, f'{updated} orders marked as Shipped.')
    
    @admin.action(description='Mark selected orders as Delivered')
    def mark_as_delivered(self, request, queryset):
        updated = queryset.update(status='delivered', completed_at=timezone.now())
        self.message_user(request, f'{updated} orders marked as Delivered.')
    
    @admin.action(description='Export to CSV')
    def export_to_csv(self, request, queryset):
        meta = self.model._meta
        field_names = ['order_number', 'user__email', 'status', 'payment_status', 'total', 'created_at']
        
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename={meta}_orders.csv'
        writer = csv.writer(response)
        
        writer.writerow(['Order Number', 'Customer Email', 'Status', 'Payment Status', 'Total', 'Created At'])
        for obj in queryset:
            writer.writerow([
                obj.order_number,
                obj.user.email,
                obj.get_status_display(),
                obj.get_payment_status_display(),
                f"{obj.total}",
                obj.created_at.strftime('%Y-%m-%d %H:%M:%S')
            ])
        
        return response
    
    # Custom Admin URLs for Analytics Dashboard
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path('analytics-dashboard/', self.admin_site.admin_view(self.analytics_dashboard), name='orders_analytics'),
        ]
        return custom_urls + urls
    
    def analytics_dashboard(self, request):
        """Custom analytics dashboard view"""
        # Date ranges
        today = timezone.now().date()
        thirty_days_ago = today - timedelta(days=30)
        seven_days_ago = today - timedelta(days=7)
        
        # Today's stats
        today_orders = Order.objects.filter(created_at__date=today, payment_status='paid')
        today_revenue = today_orders.aggregate(total=Sum('total'))['total'] or Decimal('0')
        today_count = today_orders.count()
        
        # This week's stats
        week_orders = Order.objects.filter(created_at__date__gte=seven_days_ago, payment_status='paid')
        week_revenue = week_orders.aggregate(total=Sum('total'))['total'] or Decimal('0')
        week_count = week_orders.count()
        
        # Last 30 days stats
        month_orders = Order.objects.filter(created_at__date__gte=thirty_days_ago, payment_status='paid')
        month_revenue = month_orders.aggregate(total=Sum('total'))['total'] or Decimal('0')
        month_count = month_orders.count()
        
        # Average order value
        avg_order_value = month_orders.aggregate(avg=Avg('total'))['avg'] or Decimal('0')
        
        # Top 10 customers (last 30 days)
        top_customers = (
            Order.objects.filter(payment_status='paid', created_at__date__gte=thirty_days_ago)
            .values('user__email', 'user__first_name', 'user__last_name')
            .annotate(
                total_spent=Sum('total'),
                order_count=Count('id')
            )
            .order_by('-total_spent')[:10]
        )
        
        # Top 10 products (last 30 days)
        top_products = (
            OrderItem.objects.filter(
                order__payment_status='paid',
                order__created_at__date__gte=thirty_days_ago
            )
            .values('product__name', 'product__category')
            .annotate(
                quantity_sold=Sum('quantity'),
                revenue=Sum('subtotal')
            )
            .order_by('-quantity_sold')[:10]
        )
        
        # Low stock products
        low_stock_products = Product.objects.filter(
            stock__lte=F('low_stock_threshold'),
            status='active'
        ).order_by('stock')[:10]
        
        # Out of stock products
        out_of_stock_products = Product.objects.filter(stock=0, status='active').count()
        
        # Recent orders
        recent_orders = Order.objects.all().select_related('user')[:10]
        
        # Order status distribution
        status_distribution = Order.objects.values('status').annotate(count=Count('id'))
        
        # Payment status distribution
        payment_distribution = Order.objects.values('payment_status').annotate(count=Count('id'))
        
        context = {
            'title': 'Analytics Dashboard',
            'today_revenue': today_revenue,
            'today_count': today_count,
            'week_revenue': week_revenue,
            'week_count': week_count,
            'month_revenue': month_revenue,
            'month_count': month_count,
            'avg_order_value': avg_order_value,
            'top_customers': top_customers,
            'top_products': top_products,
            'low_stock_products': low_stock_products,
            'out_of_stock_count': out_of_stock_products,
            'recent_orders': recent_orders,
            'status_distribution': status_distribution,
            'payment_distribution': payment_distribution,
        }
        
        return render(request, 'admin/orders/analytics_dashboard.html', context)


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ('reference', 'order_link', 'amount_formatted', 'status_badge', 'created_at_formatted')
    list_filter = ('status', 'created_at')
    search_fields = ('reference', 'order__order_number', 'order__user__email')
    readonly_fields = ('reference', 'order', 'amount', 'status', 'gateway_response', 'created_at')
    date_hierarchy = 'created_at'
    
    def order_link(self, obj):
        from django.urls import reverse
        from django.utils.html import format_html
        url = reverse('admin:orders_order_change', args=[obj.order.id])
        return format_html('<a href="{}">{}</a>', url, obj.order.order_number)
    order_link.short_description = 'Order'
    
    def amount_formatted(self, obj):
        formatted_amount = '{:,.2f}'.format(float(obj.amount))
        return format_html('₦{}', formatted_amount)
    amount_formatted.short_description = 'Amount'
    amount_formatted.admin_order_field = 'amount'
    
    def status_badge(self, obj):
        colors = {
            'pending': '#fbbf24',
            'success': '#10b981',
            'failed': '#ef4444',
        }
        return format_html(
            '<span style="background-color: {}; color: white; padding: 3px 10px; border-radius: 5px; font-weight: bold;">{}</span>',
            colors.get(obj.status, '#6b7280'),
            obj.get_status_display()
        )
    status_badge.short_description = 'Status'
    
    def created_at_formatted(self, obj):
        return obj.created_at.strftime('%b %d, %Y %I:%M %p')
    created_at_formatted.short_description = 'Created'
    created_at_formatted.admin_order_field = 'created_at'
    
    def has_add_permission(self, request):
        return False
    
    def has_delete_permission(self, request, obj=None):
        return False


# Add link to analytics dashboard in admin site
from django.contrib.admin import AdminSite

# Override the default admin site index to add analytics link
original_index = admin.site.index

def custom_index(request, extra_context=None):
    extra_context = extra_context or {}
    extra_context['show_analytics'] = True
    return original_index(request, extra_context)

admin.site.index = custom_index