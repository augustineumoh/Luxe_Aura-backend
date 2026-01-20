# cart/views.py
from rest_framework import viewsets, permissions, status, filters
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated, IsAdminUser
from django.shortcuts import get_object_or_404
from django.db import models
from django_filters.rest_framework import DjangoFilterBackend
from django.contrib.auth import get_user_model
from .models import Product, StockHistory, CartItem
from .serializer import (
    ProductSerializer, ProductCreateUpdateSerializer,
    StockHistorySerializer, StockAdjustmentSerializer,
    CartItemSerializer
)

User = get_user_model()


class ProductViewSet(viewsets.ModelViewSet):
    """
    Complete CRUD operations for products with inventory management
    """
    queryset = Product.objects.all()
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['category', 'status']
    search_fields = ['name', 'description', 'sku']
    ordering_fields = ['name', 'price', 'stock', 'created_at']
    ordering = ['-created_at']
    
    def get_serializer_class(self):
        if self.action in ['create', 'update', 'partial_update']:
            return ProductCreateUpdateSerializer
        return ProductSerializer
    
    def get_permissions(self):
        """
        Allow anyone to list/retrieve products
        Only admins can create/update/delete
        """
        if self.action in ['list', 'retrieve']:
            return [AllowAny()]
        return [IsAdminUser()]
    
    def perform_create(self, serializer):
        """Track who created the product"""
        serializer.save(created_by=self.request.user)
    
    def perform_update(self, serializer):
        """Track stock changes when updating"""
        instance = self.get_object()
        old_stock = instance.stock
        new_instance = serializer.save()
        
        if old_stock != new_instance.stock:
            # Create stock history entry
            StockHistory.objects.create(
                product=new_instance,
                action='adjustment',
                quantity=abs(new_instance.stock - old_stock),
                previous_stock=old_stock,
                new_stock=new_instance.stock,
                notes=f"Stock updated from {old_stock} to {new_instance.stock}",
                created_by=self.request.user
            )
    
    @action(detail=False, methods=['get'], permission_classes=[IsAdminUser])
    def low_stock_alerts(self, request):
        """Get all products with low stock"""
        low_stock_products = self.queryset.filter(
            stock__lte=models.F('low_stock_threshold'),
            status='active'
        )
        serializer = self.get_serializer(low_stock_products, many=True)
        return Response({
            'count': low_stock_products.count(),
            'products': serializer.data
        })
    
    @action(detail=False, methods=['get'], permission_classes=[IsAdminUser])
    def out_of_stock(self, request):
        """Get all out of stock products"""
        out_of_stock_products = self.queryset.filter(stock=0, status='active')
        serializer = self.get_serializer(out_of_stock_products, many=True)
        return Response({
            'count': out_of_stock_products.count(),
            'products': serializer.data
        })
    
    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def adjust_stock(self, request, pk=None):
        """Adjust product stock with history tracking"""
        product = self.get_object()
        serializer = StockAdjustmentSerializer(data=request.data)
        
        if serializer.is_valid():
            action_type = serializer.validated_data['action']
            quantity = serializer.validated_data['quantity']
            notes = serializer.validated_data.get('notes', '')
            
            previous_stock = product.stock
            
            if action_type == 'add':
                product.stock += quantity
            elif action_type == 'remove':
                if product.stock < quantity:
                    return Response(
                        {'error': 'Insufficient stock'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                product.stock -= quantity
            elif action_type == 'adjustment':
                product.stock = quantity
            
            product.save()
            
            # Create stock history
            StockHistory.objects.create(
                product=product,
                action=action_type,
                quantity=quantity,
                previous_stock=previous_stock,
                new_stock=product.stock,
                notes=notes,
                created_by=request.user
            )
            
            return Response(
                ProductSerializer(product, context={'request': request}).data,
                status=status.HTTP_200_OK
            )
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=True, methods=['get'], permission_classes=[IsAdminUser])
    def stock_history(self, request, pk=None):
        """Get stock history for a specific product"""
        product = self.get_object()
        history = StockHistory.objects.filter(product=product)
        serializer = StockHistorySerializer(history, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'], permission_classes=[IsAdminUser])
    def inventory_report(self, request):
        """Get comprehensive inventory report"""
        total_products = self.queryset.count()
        active_products = self.queryset.filter(status='active').count()
        low_stock_count = self.queryset.filter(
            stock__lte=models.F('low_stock_threshold'),
            status='active'
        ).count()
        out_of_stock_count = self.queryset.filter(stock=0, status='active').count()
        
        total_inventory_value = sum(
            float(product.price) * product.stock 
            for product in self.queryset.filter(status='active')
        )
        
        return Response({
            'total_products': total_products,
            'active_products': active_products,
            'low_stock_alerts': low_stock_count,
            'out_of_stock': out_of_stock_count,
            'total_inventory_value': total_inventory_value,
            'categories': {
                'perfume': self.queryset.filter(category='perfume', status='active').count(),
                'jewelry': self.queryset.filter(category='jewelry', status='active').count(),
            }
        })


# ============================================
# CART VIEWS
# ============================================

@api_view(['POST'])
@permission_classes([AllowAny])
def add_to_cart(request):
    """Add item to cart"""
    print("=== Add to cart function called ===")
    
    # Get or create guest user
    if not request.user.is_authenticated:
        user, created = User.objects.get_or_create(
            username='guest',
            defaults={
                'email': 'guest@example.com',
                'is_customer': True
            }
        )
        print(f"Using guest user (created: {created})")
    else:
        user = request.user
        print(f"Using authenticated user: {user.username}")
    
    product_id = request.data.get('product_id')
    quantity = int(request.data.get('quantity', 1))
    
    print(f"Product ID: {product_id}, Quantity: {quantity}")
    
    if not product_id:
        return Response(
            {'error': 'product_id is required'}, 
            status=status.HTTP_400_BAD_REQUEST
        )

    try:
        product = Product.objects.get(pk=product_id)
        print(f"Found product: {product.name}, Price: {product.price}")
    except Product.DoesNotExist:
        print(f"Product {product_id} not found in database")
        return Response(
            {'error': f'Product with ID {product_id} not found'}, 
            status=status.HTTP_404_NOT_FOUND
        )

    # Get or create cart item
    cart_item, created = CartItem.objects.get_or_create(
        user=user,
        product=product,
        defaults={'quantity': quantity}
    )
    
    if not created:
        cart_item.quantity += quantity
        cart_item.save()
    
    print(f"Cart item {'created' if created else 'updated'} successfully")
    print(f"Cart item ID: {cart_item.id}, Quantity: {cart_item.quantity}")

    return Response(
        CartItemSerializer(cart_item).data,
        status=status.HTTP_201_CREATED if created else status.HTTP_200_OK
    )


@api_view(['GET'])
@permission_classes([AllowAny])
def get_cart(request):
    """Get all cart items"""
    print("=== Get cart function called ===")
    
    if request.user.is_authenticated:
        user = request.user
    else:
        try:
            user = User.objects.get(username='guest')
        except User.DoesNotExist:
            return Response([], status=status.HTTP_200_OK)
    
    cart_items = CartItem.objects.filter(user=user).select_related('product')
    print(f"Found {cart_items.count()} cart items for user {user.username}")
    
    serializer = CartItemSerializer(cart_items, many=True)
    return Response(serializer.data)


@api_view(['PATCH'])
@permission_classes([AllowAny])
def update_cart_item(request, pk):
    """Update cart item quantity"""
    print(f"=== Update cart item {pk} ===")
    
    try:
        cart_item = CartItem.objects.get(pk=pk)
    except CartItem.DoesNotExist:
        return Response(
            {'error': 'Cart item not found'}, 
            status=status.HTTP_404_NOT_FOUND
        )
    
    quantity = request.data.get('quantity')
    if quantity is not None:
        if int(quantity) < 1:
            return Response(
                {'error': 'Quantity must be at least 1'},
                status=status.HTTP_400_BAD_REQUEST
            )
        cart_item.quantity = int(quantity)
        cart_item.save()
        print(f"Updated cart item quantity to {quantity}")
    
    serializer = CartItemSerializer(cart_item)
    return Response(serializer.data)


@api_view(['DELETE'])
@permission_classes([AllowAny])
def delete_cart_item(request, pk):
    """Delete cart item"""
    print(f"=== Delete cart item {pk} ===")
    
    try:
        cart_item = CartItem.objects.get(pk=pk)
        cart_item.delete()
        print(f"Deleted cart item {pk}")
        return Response(status=status.HTTP_204_NO_CONTENT)
    except CartItem.DoesNotExist:
        return Response(
            {'error': 'Cart item not found'}, 
            status=status.HTTP_404_NOT_FOUND
        )


@api_view(['DELETE'])
@permission_classes([AllowAny])
def clear_cart(request):
    """Clear all cart items"""
    print("=== Clear cart ===")
    
    if request.user.is_authenticated:
        user = request.user
    else:
        try:
            user = User.objects.get(username='guest')
        except User.DoesNotExist:
            return Response({'message': 'Cart already empty'})
    
    deleted_count = CartItem.objects.filter(user=user).delete()[0]
    print(f"Deleted {deleted_count} cart items")
    
    return Response({'message': f'Deleted {deleted_count} items from cart'})