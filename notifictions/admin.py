# notifictions/admin.py
from django.contrib import admin
from django.utils.html import format_html
from django.db.models import Count, Q
from django.utils import timezone
from datetime import timedelta
from .models import NewsletterSubscriber

@admin.register(NewsletterSubscriber)
class NewsletterSubscriberAdmin(admin.ModelAdmin):
    list_display = [
        'email_display',
        'name',
        'status_badge',
        'subscribed_date',
        'days_subscribed',
        'engagement_score'
    ]
    
    list_filter = [
        'is_active',
        'subscribed_at',
        ('unsubscribed_at', admin.EmptyFieldListFilter),
    ]
    
    search_fields = ['email', 'name']
    
    readonly_fields = [
        'subscribed_at',
        'unsubscribed_at',
        'subscription_duration',
        'subscriber_info'
    ]
    
    actions = [
        'mark_as_active',
        'mark_as_inactive',
        'export_to_csv',
        'send_promotional_email'
    ]
    
    date_hierarchy = 'subscribed_at'
    
    fieldsets = (
        ('Subscriber Information', {
            'fields': ('email', 'name', 'is_active')
        }),
        ('Timestamps', {
            'fields': ('subscribed_at', 'unsubscribed_at', 'subscription_duration'),
            'classes': ('collapse',)
        }),
        ('Analytics', {
            'fields': ('subscriber_info',),
            'classes': ('collapse',)
        }),
    )
    
    def email_display(self, obj):
        """Display email with mailto link"""
        return format_html(
            '<a href="mailto:{}">{}</a>',
            obj.email,
            obj.email
        )
    email_display.short_description = 'Email Address'
    
    def status_badge(self, obj):
        """Display status with colored badge"""
        if obj.is_active:
            color = '#28a745'
            status = 'Active'
            icon = '✓'
        else:
            color = '#dc3545'
            status = 'Unsubscribed'
            icon = '✗'
        
        return format_html(
            '<span style="background-color: {}; color: white; padding: 3px 10px; '
            'border-radius: 3px; font-weight: bold;">{} {}</span>',
            color, icon, status
        )
    status_badge.short_description = 'Status'
    
    def subscribed_date(self, obj):
        """Format subscription date"""
        return obj.subscribed_at.strftime('%b %d, %Y')
    subscribed_date.short_description = 'Subscribed On'
    subscribed_date.admin_order_field = 'subscribed_at'
    
    def days_subscribed(self, obj):
        """Calculate days since subscription"""
        if obj.is_active:
            delta = timezone.now() - obj.subscribed_at
            days = delta.days
            
            if days == 0:
                return 'Today'
            elif days == 1:
                return '1 day'
            else:
                return f'{days} days'
        else:
            if obj.unsubscribed_at:
                delta = obj.unsubscribed_at - obj.subscribed_at
                return f'{delta.days} days (Unsubscribed)'
            return 'N/A'
    days_subscribed.short_description = 'Duration'
    
    def engagement_score(self, obj):
        """Calculate engagement score based on subscription duration"""
        if not obj.is_active:
            return format_html(
                '<span style="color: #6c757d;">Inactive</span>'
            )
        
        delta = timezone.now() - obj.subscribed_at
        days = delta.days
        
        if days >= 90:
            score = 'High'
            color = '#28a745'
        elif days >= 30:
            score = 'Medium'
            color = '#ffc107'
        else:
            score = 'New'
            color = '#17a2b8'
        
        return format_html(
            '<span style="color: {}; font-weight: bold;">{}</span>',
            color, score
        )
    engagement_score.short_description = 'Engagement'
    
    def subscription_duration(self, obj):
        """Display subscription duration details"""
        if obj.is_active:
            delta = timezone.now() - obj.subscribed_at
            return f'{delta.days} days ({delta.days // 7} weeks)'
        else:
            if obj.unsubscribed_at:
                delta = obj.unsubscribed_at - obj.subscribed_at
                return f'{delta.days} days (Unsubscribed on {obj.unsubscribed_at.strftime("%b %d, %Y")})'
            return 'N/A'
    subscription_duration.short_description = 'Subscription Duration'
    
    def subscriber_info(self, obj):
        """Display detailed subscriber analytics"""
        html = f"""
        <div style="background: #f8f9fa; padding: 15px; border-radius: 5px;">
            <h3 style="margin-top: 0;">Subscriber Analytics</h3>
            <table style="width: 100%;">
                <tr>
                    <td><strong>Email:</strong></td>
                    <td>{obj.email}</td>
                </tr>
                <tr>
                    <td><strong>Name:</strong></td>
                    <td>{obj.name or 'Not provided'}</td>
                </tr>
                <tr>
                    <td><strong>Status:</strong></td>
                    <td>{'Active' if obj.is_active else 'Unsubscribed'}</td>
                </tr>
                <tr>
                    <td><strong>Subscribed:</strong></td>
                    <td>{obj.subscribed_at.strftime('%B %d, %Y at %I:%M %p')}</td>
                </tr>
                <tr>
                    <td><strong>Subscription Age:</strong></td>
                    <td>{(timezone.now() - obj.subscribed_at).days} days</td>
                </tr>
            </table>
        </div>
        """
        return format_html(html)
    subscriber_info.short_description = 'Subscriber Details'
    
    # Admin Actions
    def mark_as_active(self, request, queryset):
        """Mark selected subscribers as active"""
        updated = queryset.update(is_active=True, unsubscribed_at=None)
        self.message_user(request, f'{updated} subscriber(s) marked as active.')
    mark_as_active.short_description = 'Mark selected as Active'
    
    def mark_as_inactive(self, request, queryset):
        """Mark selected subscribers as inactive"""
        updated = queryset.update(is_active=False, unsubscribed_at=timezone.now())
        self.message_user(request, f'{updated} subscriber(s) marked as inactive.')
    mark_as_inactive.short_description = 'Mark selected as Inactive'
    
    def export_to_csv(self, request, queryset):
        """Export selected subscribers to CSV"""
        import csv
        from django.http import HttpResponse
        
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="newsletter_subscribers.csv"'
        
        writer = csv.writer(response)
        writer.writerow(['Email', 'Name', 'Status', 'Subscribed Date', 'Days Subscribed'])
        
        for subscriber in queryset:
            writer.writerow([
                subscriber.email,
                subscriber.name or 'N/A',
                'Active' if subscriber.is_active else 'Unsubscribed',
                subscriber.subscribed_at.strftime('%Y-%m-%d'),
                (timezone.now() - subscriber.subscribed_at).days
            ])
        
        return response
    export_to_csv.short_description = 'Export to CSV'
    
    def send_promotional_email(self, request, queryset):
        """Send promotional email to selected subscribers"""
        from django.core.mail import send_mass_mail
        
        active_subscribers = queryset.filter(is_active=True)
        count = active_subscribers.count()
        
        if count == 0:
            self.message_user(request, 'No active subscribers selected.', level='warning')
            return
        
        # TODO: Implement actual email sending
        self.message_user(
            request, 
            f'Promotional email would be sent to {count} subscriber(s). (Not implemented yet)',
            level='info'
        )
    send_promotional_email.short_description = 'Send promotional email'
    
    def get_queryset(self, request):
        """Optimize queryset with annotations"""
        queryset = super().get_queryset(request)
        return queryset
    
    def changelist_view(self, request, extra_context=None):
        """Add custom statistics to changelist"""
        extra_context = extra_context or {}
        
        # Calculate statistics
        total_subscribers = NewsletterSubscriber.objects.count()
        active_subscribers = NewsletterSubscriber.objects.filter(is_active=True).count()
        inactive_subscribers = total_subscribers - active_subscribers
        
        # Recent subscriptions (last 7 days)
        week_ago = timezone.now() - timedelta(days=7)
        recent_subscriptions = NewsletterSubscriber.objects.filter(
            subscribed_at__gte=week_ago
        ).count()
        
        # This month subscriptions
        month_start = timezone.now().replace(day=1, hour=0, minute=0, second=0)
        month_subscriptions = NewsletterSubscriber.objects.filter(
            subscribed_at__gte=month_start
        ).count()
        
        extra_context['total_subscribers'] = total_subscribers
        extra_context['active_subscribers'] = active_subscribers
        extra_context['inactive_subscribers'] = inactive_subscribers
        extra_context['recent_subscriptions'] = recent_subscriptions
        extra_context['month_subscriptions'] = month_subscriptions
        extra_context['active_percentage'] = (
            round((active_subscribers / total_subscribers * 100), 1) 
            if total_subscribers > 0 else 0
        )
        
        return super().changelist_view(request, extra_context=extra_context)


# Custom Admin Site Title
admin.site.site_header = "Luxe Aura Administration"
admin.site.site_title = "Luxe Aura Admin"
admin.site.index_title = "Welcome to Luxe Aura Admin Portal"