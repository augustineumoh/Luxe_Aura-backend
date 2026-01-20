from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from rest_framework import status
from django.core.mail import send_mail
from django.conf import settings
import logging
from .models import NewsletterSubscriber
from django.utils.html import strip_tags

logger = logging.getLogger(__name__)


@api_view(['POST'])
@permission_classes([AllowAny])  # Allow anyone to subscribe
def subscribe_newsletter(request):
    """Simple newsletter subscription"""
    email = request.data.get('email')
    
    # Validate email
    if not email:
        return Response({
            'error': 'Email is required'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    # Basic email validation
    if '@' not in email or '.' not in email:
        return Response({
            'error': 'Invalid email address'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    try:
        # Send welcome email
        subject = 'Welcome to Luxe Aura Newsletter! ✨'
        message = f'''
Dear Subscriber,

Thank you for joining Luxe Aura!

You'll now receive:
• Exclusive discount codes
• Early access to new collections
• Beauty tips and styling inspiration
• Special birthday surprises

Welcome to a world of elegance!

The Luxe Aura Team
        '''
        
        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[email],
            fail_silently=False,
        )
        
        logger.info(f"Newsletter subscription: {email}")
        
        return Response({
            'message': 'Successfully subscribed! Check your email.',
            'email': email
        }, status=status.HTTP_201_CREATED)
        
    except Exception as e:
        logger.error(f"Newsletter error: {str(e)}")
        return Response({
            'error': 'Failed to subscribe. Please try again later.'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


def send_welcome_email(email, name=None):
    """Send welcome email to new subscriber"""
    subject = 'Welcome to Luxe Aura Newsletter! ✨'
    
    # Create HTML email content
    html_message = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <style>
            body {{ font-family: 'Georgia', serif; background-color: #fef5f0; margin: 0; padding: 0; }}
            .container {{ max-width: 600px; margin: 0 auto; background-color: white; }}
            .header {{ background: linear-gradient(135deg, #8B4555 0%, #B76E79 100%); 
                       padding: 40px 20px; text-align: center; }}
            .header h1 {{ color: #fffff0; margin: 0; font-size: 32px; }}
            .content {{ padding: 40px 30px; color: #333; line-height: 1.6; }}
            .cta-button {{ display: inline-block; background-color: #8B4555; color: white; 
                          padding: 15px 40px; text-decoration: none; border-radius: 50px; 
                          margin: 20px 0; font-weight: bold; }}
            .footer {{ background-color: #f9f9f9; padding: 20px; text-align: center; 
                      font-size: 12px; color: #666; }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>Welcome to Luxe Aura</h1>
                <p style="color: #fffff0; font-style: italic;">Elevate Your Elegance</p>
            </div>
            
            <div class="content">
                <p>Dear {name or 'Valued Customer'},</p>
                
                <p>Thank you for joining the Luxe Aura community! You're now part of an exclusive circle 
                that values elegance, luxury, and timeless style.</p>
                
                <p><strong>As a subscriber, you'll receive:</strong></p>
                <ul>
                    <li>🎁 Exclusive discount codes and early access to sales</li>
                    <li>✨ First look at new perfume and jewelry collections</li>
                    <li>📖 Beauty tips and styling inspiration from The Luxe Journal</li>
                    <li>🎉 Special birthday surprises</li>
                </ul>
                
                <div style="text-align: center;">
                    <a href="{settings.FRONTEND_URL}/shop_all" class="cta-button">
                        Start Shopping
                    </a>
                </div>
                
                <p style="margin-top: 30px;">Welcome to a world of elegance,<br>
                <em>The Luxe Aura Team</em></p>
            </div>
            
            <div class="footer">
                <p>You're receiving this email because you subscribed to Luxe Aura newsletter.</p>
                <p><a href="{settings.FRONTEND_URL}/unsubscribe?email={email}" 
                     style="color: #8B4555;">Unsubscribe</a> | 
                   <a href="{settings.FRONTEND_URL}/privacy" style="color: #8B4555;">Privacy Policy</a></p>
                <p>© {2026} Luxe Aura. All rights reserved.<br>
                Lagos, Nigeria</p>
            </div>
        </div>
    </body>
    </html>
    """
    
    plain_message = strip_tags(html_message)
    
    try:
        send_mail(
            subject=subject,
            message=plain_message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[email],
            html_message=html_message,
            fail_silently=False,
        )
        logger.info(f"Welcome email sent to {email}")
    except Exception as e:
        logger.error(f"Failed to send welcome email to {email}: {str(e)}")
        raise


@api_view(['POST'])
@permission_classes([AllowAny])
def unsubscribe_newsletter(request):
    """Unsubscribe from newsletter"""
    email = request.data.get('email')
    
    try:
        subscriber = NewsletterSubscriber.objects.get(email=email, is_active=True)
        subscriber.is_active = False
        subscriber.save()
        
        return Response({
            'message': 'Successfully unsubscribed.'
        }, status=status.HTTP_200_OK)
    except NewsletterSubscriber.DoesNotExist:
        return Response({
            'error': 'Email not found in our subscription list.'
        }, status=status.HTTP_404_NOT_FOUND)

