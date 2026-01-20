from django.contrib import admin
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from django.urls import reverse
from django.db.models import F
from .models import Product, StockHistory, CartItem

class StockHistoryInline(admin.TabularInline):
    model = StockHistory
    extra = 0
    readonly_fields = ('action', 'quantity', 'previous_stock', 'new_stock', 'created_by', 'created_at')
    can_delete = False
    
    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'product_image_thumbnail',
        'name',
        'category',
        'formatted_price',
        'stock_display',
        'stock_status',
        'status',
        'created_at'
    )
    list_filter = ('category', 'status', 'created_at')
    search_fields = ('name', 'description', 'sku')
    ordering = ('-created_at',)
    list_per_page = 50
    readonly_fields = ('slug', 'created_at', 'updated_at', 'profit_margin_display')
    inlines = [StockHistoryInline]
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'slug', 'description', 'category', 'status', 'sku')
        }),
        ('Pricing', {
            'fields': ('price', 'cost_price', 'profit_margin_display')
        }),
        ('Inventory', {
            'fields': ('stock', 'low_stock_threshold'),
            'description': 'Manage product inventory and stock alerts'
        }),
        ('Media', {
            'fields': ('image',)
        }),
        ('Metadata', {
            'fields': ('created_by', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    actions = ['mark_as_active', 'mark_as_inactive', 'export_low_stock_report']
    
    def product_image_thumbnail(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" style="width: 60px; height: 60px; border-radius: 8px; object-fit: cover;" />',
                obj.image.url
            )
        # Use mark_safe for static HTML (format_html requires args/kwargs)
        return mark_safe(
            '<div style="width: 60px; height: 60px; border-radius: 8px; background: #f0f0f0; display: flex; align-items: center; justify-content: center; color: #999; font-size: 10px;">No Image</div>'
        )
    product_image_thumbnail.short_description = "Image"
    
    # replace the existing formatted_price method with this

    def formatted_price(self, obj):
        """
        Safely format price for display in the admin.
        We first convert/format the numeric value to a string, then pass it to format_html.
        This avoids ValueError if the underlying value is not a plain numeric type.
        """
        try:
            # coerce Decimal/str/others to float for formatting. Fall back to str if that fails.
            price_value = float(obj.price) if obj.price is not None else 0.0
            formatted = "{:,.2f}".format(price_value)
        except Exception:
            # If conversion fails, fall back to string representation
            formatted = str(obj.price) if obj.price is not None else "0.00"

        # pass the already-formatted string into format_html (no numeric format codes here)
        return format_html(
            '<span style="font-weight: bold; color: #2563eb;">₦{}</span>',
            formatted
        )
    
    def stock_display(self, obj):
        return f"{obj.stock} units"
    stock_display.short_description = "Stock"
    stock_display.admin_order_field = 'stock'
    
    def stock_status(self, obj):
        # These strings are static HTML -> use mark_safe
        if obj.is_out_of_stock:
            return mark_safe(
                '<span style="background: #ef4444; color: white; padding: 4px 8px; border-radius: 4px; font-weight: bold; font-size: 11px;">OUT OF STOCK</span>'
            )
        elif obj.is_low_stock:
            return mark_safe(
                '<span style="background: #f59e0b; color: white; padding: 4px 8px; border-radius: 4px; font-weight: bold; font-size: 11px;">LOW STOCK</span>'
            )
        else:
            return mark_safe(
                '<span style="background: #10b981; color: white; padding: 4px 8px; border-radius: 4px; font-weight: bold; font-size: 11px;">IN STOCK</span>'
            )
    stock_status.short_description = "Inventory Status"
    
    def profit_margin_display(self, obj):
        if obj.profit_margin:
            return f"{obj.profit_margin:.2f}%"
        return "N/A"
    profit_margin_display.short_description = "Profit Margin"
    
    def mark_as_active(self, request, queryset):
        updated = queryset.update(status='active')
        self.message_user(request, f"{updated} products marked as active.")
    mark_as_active.short_description = "Mark selected as Active"
    
    def mark_as_inactive(self, request, queryset):
        updated = queryset.update(status='inactive')
        self.message_user(request, f"{updated} products marked as inactive.")
    mark_as_inactive.short_description = "Mark selected as Inactive"
    
    def export_low_stock_report(self, request, queryset):
        low_stock = queryset.filter(stock__lte=F('low_stock_threshold'))
        # Here you could generate a CSV or PDF report
        self.message_user(request, f"Found {low_stock.count()} products with low stock.")
    export_low_stock_report.short_description = "Export Low Stock Report"
    
    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(StockHistory)
class StockHistoryAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'product',
        'action',
        'quantity',
        'previous_stock',
        'new_stock',
        'created_by',
        'created_at'
    )
    list_filter = ('action', 'created_at')
    search_fields = ('product__name', 'notes')
    ordering = ('-created_at',)
    readonly_fields = ('product', 'action', 'quantity', 'previous_stock', 'new_stock', 'created_by', 'created_at')
    
    def has_add_permission(self, request):
        return False
    
    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(CartItem)
class CartItemAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'user',
        'get_product_name',
        'quantity',
        'get_total_price',
        'added_at'
    )
    list_filter = ('added_at',)
    search_fields = ('user__username', 'product__name')
    ordering = ('-added_at',)
    
    def get_product_name(self, obj):
        return obj.product.name
    get_product_name.short_description = "Product"
    
    def get_total_price(self, obj):
        return f"₦{obj.total_price:,.2f}"
    get_total_price.short_description = "Total Price"