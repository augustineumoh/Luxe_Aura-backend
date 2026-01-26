# account/views.py
from rest_framework import generics, permissions, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, FormParser
from django.contrib.auth import authenticate
from rest_framework_simplejwt.tokens import RefreshToken
from .models import User, Address
from .serializers import (
    RegisterSerializer, UserSerializer, UserUpdateSerializer,
    ChangePasswordSerializer, AddressSerializer
)
from rest_framework.decorators import action   
from rest_framework import viewsets
from .models import Wishlist, LoyaltyPoints
from .serializers import WishlistSerializer, LoyaltyPointsSerializer, PointsTransactionSerializer
from django.conf import settings


class RegisterView(generics.CreateAPIView):
    """Register a new user"""
    queryset = User.objects.all()
    permission_classes = [permissions.AllowAny]
    serializer_class = RegisterSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        
        refresh = RefreshToken.for_user(user)
        
        return Response({
            'user': UserSerializer(user, context={'request': request}).data,
            'tokens': {
                'refresh': str(refresh),
                'access': str(refresh.access_token),
            },
            'message': 'User registered successfully'
        }, status=status.HTTP_201_CREATED)


@api_view(['POST'])
@permission_classes([permissions.AllowAny])
def login_view(request):
    """Login user and return JWT tokens"""
    username = request.data.get('username')
    password = request.data.get('password')
    
    if not username or not password:
        return Response(
            {'error': 'Please provide both username and password'},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    user = authenticate(username=username, password=password)
    
    if user is not None:
        refresh = RefreshToken.for_user(user)
        return Response({
            'user': UserSerializer(user, context={'request': request}).data,
            'tokens': {
                'refresh': str(refresh),
                'access': str(refresh.access_token),
            }
        })
    else:
        return Response(
            {'error': 'Invalid credentials'},
            status=status.HTTP_401_UNAUTHORIZED
        )


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def current_user(request):
    """Get current authenticated user"""
    serializer = UserSerializer(request.user, context={'request': request})
    return Response(serializer.data)


class ProfileView(generics.RetrieveUpdateAPIView):
    """Get and update user profile"""
    serializer_class = UserUpdateSerializer
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]  # ✅ Allow file upload

    def get_object(self):
        return self.request.user
    
    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        
        # Return full user data
        return Response(UserSerializer(instance, context={'request': request}).data)


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def change_password(request):
    """Change user password"""
    serializer = ChangePasswordSerializer(data=request.data)
    
    if serializer.is_valid():
        user = request.user
        
        # Check old password
        if not user.check_password(serializer.data.get('old_password')):
            return Response(
                {'error': 'Wrong password'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Set new password
        user.set_password(serializer.data.get('new_password'))
        user.save()
        
        return Response({'message': 'Password changed successfully'})
    
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def logout_view(request):
    """Logout user"""
    try:
        refresh_token = request.data.get('refresh_token')
        if refresh_token:
            token = RefreshToken(refresh_token)
            token.blacklist()
        return Response({'message': 'Successfully logged out'})
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


# Address Views
class AddressListCreateView(generics.ListCreateAPIView):
    """List and create addresses for authenticated user"""
    serializer_class = AddressSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Address.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class AddressDetailView(generics.RetrieveUpdateDestroyAPIView):
    """Retrieve, update, delete address"""
    serializer_class = AddressSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Address.objects.filter(user=self.request.user)

class WishlistViewSet(viewsets.ModelViewSet):
    serializer_class = WishlistSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        return Wishlist.objects.filter(user=self.request.user).select_related('product')
    
    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class LoyaltyPointsViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = LoyaltyPointsSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        return LoyaltyPoints.objects.filter(user=self.request.user)
    
    @action(detail=False, methods=['get'])
    def my_points(self, request):
        loyalty, created = LoyaltyPoints.objects.get_or_create(user=request.user)
        return Response(LoyaltyPointsSerializer(loyalty).data)
    
    @action(detail=False, methods=['get'])
    def transactions(self, request):
        loyalty = LoyaltyPoints.objects.get(user=request.user)
        transactions = loyalty.transactions.all()[:20]
        return Response(PointsTransactionSerializer(transactions, many=True).data)


# Update ProfileView to include purchase history
@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def purchase_history(request):
    """Get user's purchase history"""
    from orders.models import Order
    from orders.serializer import OrderSerializer
    
    orders = Order.objects.filter(
        user=request.user,
        payment_status='paid'
    ).order_by('-created_at')
    
    return Response(OrderSerializer(orders, many=True).data)

# accounts/views.py - Add these imports and functions

from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import force_bytes, force_str
from django.core.mail import send_mail
from django.template.loader import render_to_string
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework import status
from .models import User
import logging

logger = logging.getLogger(__name__)


@api_view(['POST'])
@permission_classes([AllowAny])
def forgot_password(request):
    """
    Send password reset email to user
    Request body: {"email": "user@example.com"}
    """
    email = request.data.get('email', '').strip()
    
    if not email:
        return Response(
            {'error': 'Email is required'},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    try:
        user = User.objects.get(email__iexact=email, is_active=True)
    except User.DoesNotExist:
        # Don't reveal if user exists for security
        return Response({
            'message': 'If an account exists with this email, you will receive password reset instructions.'
        })
    
    # Generate password reset token
    token = default_token_generator.make_token(user)
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    
    # Create reset link
    reset_link = f"{settings.FRONTEND_URL}/{settings.FRONTEND_RESET_PASSWORD_PATH}/{uid}/{token}"


    

    # Send email
    try:
        subject = 'Reset Your Luxe Aura Password'
        
        html_message = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <style>
                body {{ font-family: 'Georgia', serif; background-color: #fef5f0; margin: 0; padding: 0; }}
                .container {{ max-width: 600px; margin: 0 auto; background-color: white; }}
                .header {{ background: linear-gradient(135deg, #8B4555 0%, #B76E79 100%); 
                           padding: 40px 20px; text-align: center; }}
                .header h1 {{ color: #fffff0; margin: 0; font-size: 28px; }}
                .content {{ padding: 40px 30px; color: #333; line-height: 1.6; }}
                .button {{ display: inline-block; background-color: #8B4555; color: white; 
                          padding: 15px 40px; text-decoration: none; border-radius: 50px; 
                          margin: 20px 0; font-weight: bold; }}
                .footer {{ background-color: #f9f9f9; padding: 20px; text-align: center; 
                          font-size: 12px; color: #666; }}
                .warning {{ background-color: #fef3c7; padding: 15px; border-radius: 8px; 
                           margin: 20px 0; border-left: 4px solid #f59e0b; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>🔐 Password Reset Request</h1>
                </div>
                
                <div class="content">
                    <p>Hi {user.first_name or user.username},</p>
                    
                    <p>We received a request to reset your password for your Luxe Aura account.</p>
                    
                    <p>Click the button below to create a new password:</p>
                    
                    <div style="text-align: center;">
                        <a href="{reset_link}" class="button">
                            Reset Password
                        </a>
                    </div>
                    
                    <div class="warning">
                        <strong>⏰ This link expires in 1 hour</strong><br>
                        For security reasons, this password reset link is only valid for 1 hour.
                    </div>
                    
                    <p style="font-size: 14px; color: #666;">
                        If the button doesn't work, copy and paste this link into your browser:<br>
                        <a href="{reset_link}" style="color: #8B4555; word-break: break-all;">{reset_link}</a>
                    </p>
                    
                    <p style="margin-top: 30px; padding-top: 20px; border-top: 1px solid #e5e7eb;">
                        <strong>Didn't request this?</strong><br>
                        If you didn't request a password reset, you can safely ignore this email. 
                        Your password will remain unchanged.
                    </p>
                    
                    <p>Best regards,<br>
                    <em>The Luxe Aura Team</em></p>
                </div>
                
                <div class="footer">
                    <p>© 2026 Luxe Aura. All rights reserved.<br>
                    Lagos, Nigeria</p>
                    <p style="margin-top: 10px;">
                        <a href="{settings.FRONTEND_URL}/contact" style="color: #8B4555;">Contact Us</a> | 
                        <a href="{settings.FRONTEND_URL}/privacy" style="color: #8B4555;">Privacy Policy</a>
                    </p>
                </div>
            </div>
        </body>
        </html>
        """
        
        plain_message = f"""
        Password Reset Request
        
        Hi {user.first_name or user.username},
        
        We received a request to reset your password for your Luxe Aura account.
        
        Click this link to create a new password:
        {reset_link}
        
        This link expires in 1 hour.
        
        If you didn't request this, you can safely ignore this email.
        
        Best regards,
        The Luxe Aura Team
        """
        
        send_mail(
            subject=subject,
            message=plain_message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            html_message=html_message,
            fail_silently=False,
        )
        
        logger.info(f"Password reset email sent to {email}")
        
        return Response({
            'message': 'Password reset instructions have been sent to your email.'
        })
        
    except Exception as e:
        logger.error(f"Failed to send password reset email: {str(e)}")
        return Response({
            'error': 'Failed to send password reset email. Please try again later.'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
@permission_classes([AllowAny])
def reset_password(request):
    """
    Reset password with token
    Request body: {
        "uid": "base64_encoded_user_id",
        "token": "reset_token",
        "new_password": "newpassword123"
    }
    """
    uid = request.data.get('uid')
    token = request.data.get('token')
    new_password = request.data.get('new_password')
    
    if not all([uid, token, new_password]):
        return Response({
            'error': 'Missing required fields'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    # Validate password strength
    if len(new_password) < 8:
        return Response({
            'error': 'Password must be at least 8 characters long'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    try:
        # Decode user ID
        user_id = force_str(urlsafe_base64_decode(uid))
        user = User.objects.get(pk=user_id)
        
        # Verify token
        if not default_token_generator.check_token(user, token):
            return Response({
                'error': 'Invalid or expired reset link. Please request a new one.'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Set new password
        user.set_password(new_password)
        user.save()
        
        # Send confirmation email
        try:
            send_mail(
                subject='Your Password Has Been Reset',
                message=f'''
Hi {user.first_name or user.username},

Your Luxe Aura password has been successfully reset.

If you didn't make this change, please contact us immediately.

Best regards,
The Luxe Aura Team
                ''',
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[user.email],
                fail_silently=True,
            )
        except Exception as e:
            logger.error(f"Failed to send password reset confirmation: {str(e)}")
        
        logger.info(f"Password reset successful for user {user.email}")
        
        return Response({
            'message': 'Password reset successful. You can now login with your new password.'
        })
        
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        return Response({
            'error': 'Invalid reset link'
        }, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
@permission_classes([AllowAny])
def validate_reset_token(request):
    """
    Validate if reset token is still valid
    Request body: {"uid": "...", "token": "..."}
    """
    uid = request.data.get('uid')
    token = request.data.get('token')
    
    if not uid or not token:
        return Response({
            'valid': False,
            'error': 'Missing token information'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    try:
        user_id = force_str(urlsafe_base64_decode(uid))
        user = User.objects.get(pk=user_id)
        
        if default_token_generator.check_token(user, token):
            return Response({
                'valid': True,
                'email': user.email
            })
        else:
            return Response({
                'valid': False,
                'error': 'Token has expired or is invalid'
            })
            
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        return Response({
            'valid': False,
            'error': 'Invalid token'
        }, status=status.HTTP_400_BAD_REQUEST)