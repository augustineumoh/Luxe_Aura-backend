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
from rest_framework import viewsets, permissions, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from django.db.models import Q

User = get_user_model()


class ProductViewSet(viewsets.ModelViewSet):
    """
    Enhanced Product ViewSet with search functionality
    """
    queryset = Product.objects.all()
    serializer_class = ProductSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    
    # Enable filtering by category and status
    filterset_fields = ['category', 'status']
    
    # Enable search on these fields
    search_fields = ['name', 'description', 'category', 'sku']
    
    # Enable ordering
    ordering_fields = ['name', 'price', 'created_at']
    ordering = ['-created_at']

    def get_permissions(self):
        """Allow anyone to list/retrieve, only admins to create/update/delete"""
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [permissions.IsAdminUser()]
        return [permissions.AllowAny()]
    
    def get_queryset(self):
        """
        Optionally restricts the returned products by filtering against
        a `search` query parameter in the URL.
        """
        queryset = Product.objects.filter(status='active').order_by('-created_at')
        
        # Get search query from URL parameter
        search_query = self.request.query_params.get('search', None)
        
        if search_query:
            # Search across multiple fields
            queryset = queryset.filter(
                Q(name__icontains=search_query) |
                Q(description__icontains=search_query) |
                Q(category__icontains=search_query) |
                Q(sku__icontains=search_query)
            ).distinct()
        
        # Filter by category if provided
        category = self.request.query_params.get('category', None)
        if category:
            queryset = queryset.filter(category=category)
        
        # Filter by price range if provided
        min_price = self.request.query_params.get('min_price', None)
        max_price = self.request.query_params.get('max_price', None)
        
        if min_price:
            queryset = queryset.filter(price__gte=min_price)
        if max_price:
            queryset = queryset.filter(price__lte=max_price)
        
        return queryset
    
    @action(detail=False, methods=['get'], url_path='search')
    def search_products(self, request):
        """
        Custom search endpoint with enhanced features
        URL: /api/cart/products/search/?q=searchterm
        """
        query = request.query_params.get('q', '').strip()
        
        if not query:
            return Response({
                'results': [],
                'count': 0,
                'message': 'No search query provided'
            })
        
        # Minimum 2 characters for search
        if len(query) < 2:
            return Response({
                'results': [],
                'count': 0,
                'message': 'Search query must be at least 2 characters'
            })
        
        # Search across multiple fields
        products = Product.objects.filter(
            Q(name__icontains=query) |
            Q(description__icontains=query) |
            Q(category__icontains=query) |
            Q(sku__icontains=query),
            status='active'
        ).distinct()[:20]  # Limit to 20 results
        
        serializer = self.get_serializer(products, many=True)
        
        return Response({
            'results': serializer.data,
            'count': products.count(),
            'query': query
        })
    
    @action(detail=False, methods=['get'], url_path='autocomplete')
    def autocomplete(self, request):
        """
        Autocomplete endpoint for search suggestions
        URL: /api/cart/products/autocomplete/?q=searchterm
        """
        query = request.query_params.get('q', '').strip()
        
        if not query or len(query) < 2:
            return Response([])
        
        # Get unique product names that match
        products = Product.objects.filter(
            Q(name__icontains=query),
            status='active'
        ).values('id', 'name', 'category', 'price', 'image')[:10]
        
        return Response(list(products))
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



