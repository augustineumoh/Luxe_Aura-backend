# account/admin.py
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.html import format_html
from .models import User, Address

@admin.register(User)
class CustomUserAdmin(BaseUserAdmin):
    list_display = (
        'username', 
        'email', 
        'full_name', 
        'phone', 
        'profile_picture_thumbnail',
        'is_customer', 
        'is_admin',
        'is_active',
        'date_joined'
    )
    list_filter = ('is_customer', 'is_admin', 'is_active', 'date_joined')
    search_fields = ('username', 'email', 'first_name', 'last_name', 'phone')
    ordering = ('-date_joined',)
    
    fieldsets = (
        (None, {'fields': ('username', 'password')}),
        ('Personal Info', {'fields': ('first_name', 'last_name', 'email', 'phone', 'profile_picture', 'bio', 'date_of_birth')}),
        ('Permissions', {'fields': ('is_active', 'is_staff', 'is_superuser', 'is_customer', 'is_admin', 'groups', 'user_permissions')}),
        ('Important dates', {'fields': ('last_login', 'date_joined')}),
    )
    
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('username', 'email', 'password1', 'password2', 'is_customer', 'is_admin'),
        }),
    )
    
    def full_name(self, obj):
        return f"{obj.first_name} {obj.last_name}" if obj.first_name or obj.last_name else "-"
    full_name.short_description = "Full Name"
    
    def profile_picture_thumbnail(self, obj):
        if obj.profile_picture:
            return format_html(
                '<img src="{}" style="width: 50px; height: 50px; border-radius: 50%; object-fit: cover;" />',
                obj.profile_picture.url
            )
        return format_html(
            '<div style="width: 50px; height: 50px; border-radius: 50%; background: #e0e0e0; display: flex; align-items: center; justify-content: center; font-weight: bold; color: #666;">{}</div>',
            obj.username[0].upper() if obj.username else "?"
        )
    profile_picture_thumbnail.short_description = "Photo"


@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'user',
        'full_name',
        'city',
        'state',
        'country',
        'phone',
        'is_default',
        'formatted_address'
    )
    list_filter = ('is_default', 'country', 'state')
    search_fields = ('user__username', 'full_name', 'line1', 'city', 'postal_code', 'phone')
    ordering = ('-is_default', 'user')
    
    fieldsets = (
        ('User', {'fields': ('user',)}),
        ('Contact Info', {'fields': ('full_name', 'phone')}),
        ('Address', {'fields': ('line1', 'line2', 'city', 'state', 'country', 'postal_code')}),
        ('Settings', {'fields': ('is_default',)}),
    )
    
    def formatted_address(self, obj):
        return f"{obj.line1}, {obj.city}, {obj.state}"
    formatted_address.short_description = "Address"