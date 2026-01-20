from django.contrib.auth.models import AbstractUser, Group
from django.db import models

class User(AbstractUser):
    phone = models.CharField(max_length=20, blank=True)
    is_customer = models.BooleanField(default=True)
    is_admin = models.BooleanField(default=False) 
    profile_picture = models.ImageField(upload_to='profile_pictures/', blank=True, null=True)  # ✅ Add this
    bio = models.TextField(blank=True)  # ✅ Optional: Add bio
    date_of_birth = models.DateField(blank=True, null=True)  # ✅ Optional: Add DOB 

class Address(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    full_name = models.CharField(max_length=120)
    line1 = models.CharField(max_length=200)
    line2 = models.CharField(max_length=200, blank=True)
    city = models.CharField(max_length=80)
    state = models.CharField(max_length=80)
    country = models.CharField(max_length=2) 
    postal_code = models.CharField(max_length=20, blank=True)
    phone = models.CharField(max_length=20)
    is_default = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['user'],
                condition=models.Q(is_default=True),
                name='unique_default_address_per_user'
            )
        ]

# Create your models here.
# account/models.py (add these to your existing models)

class Wishlist(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='wishlist')
    product = models.ForeignKey('cart.Product', on_delete=models.CASCADE)
    added_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ('user', 'product')
    
    def __str__(self):
        return f"{self.user.username} - {self.product.name}"


class LoyaltyPoints(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='loyalty')
    total_points = models.IntegerField(default=0)
    lifetime_points = models.IntegerField(default=0)
    tier = models.CharField(max_length=20, default='bronze')  # bronze, silver, gold, platinum
    
    def __str__(self):
        return f"{self.user.username} - {self.total_points} points"
    
    def add_points(self, points, reason=''):
        self.total_points += points
        self.lifetime_points += points
        self.update_tier()
        self.save()
        
        # Log the transaction
        PointsTransaction.objects.create(
            loyalty=self,
            points=points,
            transaction_type='earn',
            reason=reason
        )
    
    def redeem_points(self, points, reason=''):
        if self.total_points >= points:
            self.total_points -= points
            self.save()
            
            PointsTransaction.objects.create(
                loyalty=self,
                points=points,
                transaction_type='redeem',
                reason=reason
            )
            return True
        return False
    
    def update_tier(self):
        if self.lifetime_points >= 100000:
            self.tier = 'platinum'
        elif self.lifetime_points >= 50000:
            self.tier = 'gold'
        elif self.lifetime_points >= 20000:
            self.tier = 'silver'
        else:
            self.tier = 'bronze'


class PointsTransaction(models.Model):
    TRANSACTION_TYPES = [
        ('earn', 'Earned'),
        ('redeem', 'Redeemed'),
        ('expire', 'Expired'),
    ]
    
    loyalty = models.ForeignKey(LoyaltyPoints, on_delete=models.CASCADE, related_name='transactions')
    points = models.IntegerField()
    transaction_type = models.CharField(max_length=20, choices=TRANSACTION_TYPES)
    reason = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"{self.loyalty.user.username} - {self.transaction_type} - {self.points}"