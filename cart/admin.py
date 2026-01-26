# cart/admin.py
from django.contrib import admin
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from django.urls import reverse
from django.db.models import F
from .models import Product, StockHistory, CartItem


class StockHistoryInline(admin.TabularInline):
    model = StockHistory
    extra = 0
    readonly_fields = ('action', 'quantity', 'previous_stock', 'new_stock', 'notes', 'created_by', 'created_at')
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
    
    readonly_fields = ('slug', 'created_at', 'updated_at', 'created_by', 'profit_margin_display')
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
        """Display product image thumbnail"""
        if obj.image:
            try:
                return format_html(
                    '<img src="{}" style="width: 60px; height: 60px; border-radius: 8px; object-fit: cover; box-shadow: 0 2px 4px rgba(0,0,0,0.1);" />',
                    obj.image.url
                )
            except ValueError:
                return mark_safe(
                    '<div style="width: 60px; height: 60px; border-radius: 8px; background: #fef2f2; display: flex; align-items: center; justify-content: center; color: #dc2626; font-size: 10px; border: 1px solid #fecaca;">Missing</div>'
                )
        return mark_safe(
            '<div style="width: 60px; height: 60px; border-radius: 8px; background: #f3f4f6; display: flex; align-items: center; justify-content: center; color: #9ca3af; font-size: 10px;">No Image</div>'
        )
    product_image_thumbnail.short_description = "Image"
    
    def formatted_price(self, obj):
        """Display formatted price"""
        try:
            price_value = float(obj.price) if obj.price is not None else 0.0
            formatted = "{:,.2f}".format(price_value)
        except Exception:
            formatted = str(obj.price) if obj.price is not None else "0.00"
        
        return format_html(
            '<span style="font-weight: bold; color: #2563eb; font-size: 14px;">₦{}</span>',
            formatted
        )
    formatted_price.short_description = "Price"
    formatted_price.admin_order_field = 'price'
    
    def stock_display(self, obj):
        """Display stock quantity"""
        return f"{obj.stock} units"
    stock_display.short_description = "Stock"
    stock_display.admin_order_field = 'stock'
    
    def stock_status(self, obj):
        """Display stock status badge"""
        if obj.is_out_of_stock:
            return mark_safe(
                '<span style="background: #ef4444; color: white; padding: 4px 12px; border-radius: 12px; font-weight: bold; font-size: 11px; display: inline-block;">OUT OF STOCK</span>'
            )
        elif obj.is_low_stock:
            return mark_safe(
                '<span style="background: #f59e0b; color: white; padding: 4px 12px; border-radius: 12px; font-weight: bold; font-size: 11px; display: inline-block;">LOW STOCK</span>'
            )
        else:
            return mark_safe(
                '<span style="background: #10b981; color: white; padding: 4px 12px; border-radius: 12px; font-weight: bold; font-size: 11px; display: inline-block;">IN STOCK</span>'
            )
    stock_status.short_description = "Inventory Status"
    
    def profit_margin_display(self, obj):
        """Display profit margin percentage"""
        if obj.profit_margin:
            return f"{obj.profit_margin:.2f}%"
        return "N/A"
    profit_margin_display.short_description = "Profit Margin"
    
    def mark_as_active(self, request, queryset):
        """Mark selected products as active"""
        updated = queryset.update(status='active')
        self.message_user(request, f"{updated} product(s) marked as active.")
    mark_as_active.short_description = "Mark selected as Active"
    
    def mark_as_inactive(self, request, queryset):
        """Mark selected products as inactive"""
        updated = queryset.update(status='inactive')
        self.message_user(request, f"{updated} product(s) marked as inactive.")
    mark_as_inactive.short_description = "Mark selected as Inactive"
    
    def export_low_stock_report(self, request, queryset):
        """Generate low stock report"""
        low_stock = queryset.filter(stock__lte=F('low_stock_threshold'))
        self.message_user(request, f"Found {low_stock.count()} product(s) with low stock.")
    export_low_stock_report.short_description = "Export Low Stock Report"
    
    def save_model(self, request, obj, form, change):
        """Track stock changes and save model with user tracking"""
        # Track stock changes BEFORE saving
        if change and 'stock' in form.changed_data:
            # Get the old object from database
            old_obj = Product.objects.get(pk=obj.pk)
            old_stock = old_obj.stock
            new_stock = obj.stock
            
            # Calculate the difference
            stock_difference = new_stock - old_stock
            
            # Determine action type
            if stock_difference > 0:
                action = 'add'
                quantity = stock_difference
            elif stock_difference < 0:
                action = 'remove'
                quantity = abs(stock_difference)
            else:
                action = 'adjustment'
                quantity = 0
            
            # Save the product first
            super().save_model(request, obj, form, change)
            
            # Create stock history entry
            StockHistory.objects.create(
                product=obj,
                action=action,
                quantity=quantity,
                previous_stock=old_stock,
                new_stock=new_stock,
                notes=f"Stock updated via admin from {old_stock} to {new_stock}",
                created_by=request.user
            )
        else:
            # Set created_by for new products
            if not change and hasattr(obj, 'created_by'):
                obj.created_by = request.user
            
            super().save_model(request, obj, form, change)
            
            # Create initial stock history for new products
            if not change and obj.stock > 0:
                StockHistory.objects.create(
                    product=obj,
                    action='add',
                    quantity=obj.stock,
                    previous_stock=0,
                    new_stock=obj.stock,
                    notes=f"Initial stock added when product created",
                    created_by=request.user
                )
    
    def get_readonly_fields(self, request, obj=None):
        """Make certain fields readonly when editing"""
        readonly = list(self.readonly_fields)
        
        # When editing (obj exists), make slug readonly
        if obj:
            if 'slug' not in readonly:
                readonly.append('slug')
        
        return readonly


@admin.register(StockHistory)
class StockHistoryAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'product_link',
        'action_badge',
        'quantity',
        'stock_change',
        'created_by',
        'created_at_formatted'
    )
    list_filter = ('action', 'created_at')
    search_fields = ('product__name', 'notes', 'created_by__username')
    ordering = ('-created_at',)
    readonly_fields = ('product', 'action', 'quantity', 'previous_stock', 'new_stock', 'notes', 'created_by', 'created_at')
    
    fieldsets = (
        ('Stock Change Information', {
            'fields': ('product', 'action', 'quantity')
        }),
        ('Stock Levels', {
            'fields': ('previous_stock', 'new_stock')
        }),
        ('Additional Details', {
            'fields': ('notes', 'created_by', 'created_at')
        }),
    )
    
    def product_link(self, obj):
        """Link to product admin page"""
        url = reverse('admin:cart_product_change', args=[obj.product.id])
        return format_html('<a href="{}">{}</a>', url, obj.product.name)
    product_link.short_description = "Product"
    product_link.admin_order_field = 'product__name'
    
    def action_badge(self, obj):
        """Display action with color badge"""
        colors = {
            'add': '#10b981',
            'remove': '#ef4444',
            'sale': '#3b82f6',
            'return': '#8b5cf6',
            'adjustment': '#f59e0b',
        }
        return format_html(
            '<span style="background: {}; color: white; padding: 4px 12px; border-radius: 12px; font-weight: bold; font-size: 11px; display: inline-block;">{}</span>',
            colors.get(obj.action, '#6b7280'),
            obj.get_action_display()
        )
    action_badge.short_description = "Action"
    action_badge.admin_order_field = 'action'
    
    def stock_change(self, obj):
        """Display stock change arrow"""
        return format_html(
            '<span style="font-weight: bold;">{} → {}</span>',
            obj.previous_stock,
            obj.new_stock
        )
    stock_change.short_description = "Stock Change"
    
    def created_at_formatted(self, obj):
        """Display formatted date"""
        return obj.created_at.strftime('%b %d, %Y %I:%M %p')
    created_at_formatted.short_description = "Date"
    created_at_formatted.admin_order_field = 'created_at'
    
    def has_add_permission(self, request):
        return False
    
    def has_delete_permission(self, request, obj=None):
        # Only superusers can delete stock history
        return request.user.is_superuser


@admin.register(CartItem)
class CartItemAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'user_link',
        'product_link',
        'quantity',
        'get_total_price',
        'added_at_formatted'
    )
    list_filter = ('added_at',)
    search_fields = ('user__username', 'user__email', 'product__name')
    ordering = ('-added_at',)
    readonly_fields = ('added_at', 'total_price_display')
    
    fieldsets = (
        ('Cart Item Information', {
            'fields': ('user', 'product', 'quantity')
        }),
        ('Pricing', {
            'fields': ('total_price_display',)
        }),
        ('Metadata', {
            'fields': ('added_at',)
        }),
    )
    
    def user_link(self, obj):
        """Link to user admin page"""
        url = reverse('admin:accounts_user_change', args=[obj.user.id])
        return format_html('<a href="{}">{}</a>', url, obj.user.username)
    user_link.short_description = "User"
    user_link.admin_order_field = 'user__username'
    
    def product_link(self, obj):
        """Link to product admin page"""
        url = reverse('admin:cart_product_change', args=[obj.product.id])
        return format_html('<a href="{}">{}</a>', url, obj.product.name)
    product_link.short_description = "Product"
    product_link.admin_order_field = 'product__name'
    
    def get_total_price(self, obj):
        """Display formatted total price"""
        try:
            formatted_price = "{:,.2f}".format(float(obj.total_price))
            return format_html(
                '<span style="font-weight: bold; color: #2563eb;">₦{}</span>',
                formatted_price
            )
        except:
            return "₦0.00"
    get_total_price.short_description = "Total Price"
    
    def total_price_display(self, obj):
        """Display total price in readonly field"""
        try:
            return f"₦{obj.total_price:,.2f}"
        except:
            return "₦0.00"
    total_price_display.short_description = "Total Price"
    
    def added_at_formatted(self, obj):
        """Display formatted date"""
        return obj.added_at.strftime('%b %d, %Y %I:%M %p')
    added_at_formatted.short_description = "Added"
    added_at_formatted.admin_order_field = 'added_at'


# Customize admin site
admin.site.site_header = "Luxe Aura Administration"
admin.site.site_title = "Luxe Aura Admin"
admin.site.index_title = "Welcome to Luxe Aura Admin Portal"