# cart/serializers.py
from rest_framework import serializers
from .models import CartItem, Product# cart/serializers.py
from rest_framework import serializers
from .models import Product, StockHistory, CartItem


class ProductSerializer(serializers.ModelSerializer):
    is_low_stock = serializers.BooleanField(read_only=True)
    is_out_of_stock = serializers.BooleanField(read_only=True)
    profit_margin = serializers.DecimalField(max_digits=5, decimal_places=2, read_only=True)
    image_url = serializers.SerializerMethodField()
    
    class Meta:
        model = Product
        fields = [
            'id', 'name', 'slug', 'description', 'category', 'status',
            'price', 'cost_price', 'stock', 'low_stock_threshold', 'sku',
            'image', 'image_url', 'is_low_stock', 'is_out_of_stock',
            'profit_margin', 'created_at', 'updated_at'
        ]
        read_only_fields = ['slug', 'created_at', 'updated_at']
    
    def get_image_url(self, obj):
        if obj.image:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.image.url)
        return None


class ProductCreateUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Product
        fields = [
            'name', 'description', 'category', 'status',
            'price', 'cost_price', 'stock', 'low_stock_threshold',
            'sku', 'image'
        ]
    
    def validate_price(self, value):
        if value <= 0:
            raise serializers.ValidationError("Price must be greater than zero.")
        return value
    
    def validate_stock(self, value):
        if value < 0:
            raise serializers.ValidationError("Stock cannot be negative.")
        return value


class StockHistorySerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source='product.name', read_only=True)
    created_by_username = serializers.CharField(source='created_by.username', read_only=True)
    
    class Meta:
        model = StockHistory
        fields = [
            'id', 'product', 'product_name', 'action', 'quantity',
            'previous_stock', 'new_stock', 'notes', 'created_by',
            'created_by_username', 'created_at'
        ]
        read_only_fields = ['previous_stock', 'new_stock', 'created_at']


class StockAdjustmentSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=['add', 'remove', 'adjustment'])
    quantity = serializers.IntegerField(min_value=1)
    notes = serializers.CharField(required=False, allow_blank=True)


class CartItemSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)
    total_price = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = CartItem
        fields = ['id', 'product', 'quantity', 'total_price', 'added_at']


