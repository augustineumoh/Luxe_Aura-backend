# Add this to your orders/serializer.py file

from rest_framework import serializers
from .models import Order, OrderItem, Transaction
from cart.models import Product


class ProductMinimalSerializer(serializers.ModelSerializer):
    """Minimal product info for order items"""
    image_url = serializers.SerializerMethodField()
    
    class Meta:
        model = Product
        fields = ['id', 'name', 'image', 'image_url']
    
    def get_image_url(self, obj):
        """Return absolute URL for product image"""
        request = self.context.get('request')
        if obj.image:
            try:
                if request:
                    return request.build_absolute_uri(obj.image.url)
                return obj.image.url
            except (ValueError, AttributeError):
                return None
        return None


class OrderItemSerializer(serializers.ModelSerializer):
    product = ProductMinimalSerializer(read_only=True)
    product_image = serializers.SerializerMethodField()
    product_name = serializers.CharField(source='product.name', read_only=True)
    subtotal = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    
    class Meta:
        model = OrderItem
        fields = [
            'id', 
            'product', 
            'product_name',
            'product_image',
            'quantity', 
            'price', 
            'subtotal'
        ]
    
    def get_product_image(self, obj):
        """Get product image URL - try multiple sources"""
        request = self.context.get('request')
        
        # Try the product_image field if it exists on OrderItem model
        if hasattr(obj, 'product_image') and obj.product_image:
            return obj.product_image
        
        # Fallback to product's image
        if obj.product and obj.product.image:
            try:
                if request:
                    return request.build_absolute_uri(obj.product.image.url)
                return obj.product.image.url
            except (ValueError, AttributeError):
                pass
        
        return None


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    
    class Meta:
        model = Order
        fields = [
            'id',
            'order_number',
            'user',
            'status',
            'payment_status',
            'subtotal',
            'shipping_cost',
            'tax',
            'total',
            'shipping_address',
            'notes',
            'created_at',
            'updated_at',
            'items',
            'paystack_reference',
            'transaction_id'
        ]
        read_only_fields = ['order_number', 'created_at', 'updated_at']


class CheckoutSerializer(serializers.Serializer):
    shipping_address_id = serializers.IntegerField()
    notes = serializers.CharField(required=False, allow_blank=True)


class TransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Transaction
        fields = '__all__'