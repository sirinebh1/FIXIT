from django.contrib import admin
from .models import Category, Professional, Review, Service, Booking, Subscription, SubscriptionPlan,Notification


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display  = ('name', 'icon', 'professional_count')
    search_fields = ('name',)

    def professional_count(self, obj):
        return obj.professionals.count()
    professional_count.short_description = 'Professionnels'


@admin.register(Professional)
class ProfessionalAdmin(admin.ModelAdmin):
    list_display  = ('name', 'category', 'location', 'rating', 'is_verified', 'is_pending_approval', 'is_active')
    list_filter   = ('is_verified', 'is_active', 'is_pending_approval', 'category')
    search_fields = ('user__first_name', 'user__last_name', 'location')
    readonly_fields = ('created_at', 'updated_at', 'approval_date')
    actions = ['approve_professionals', 'reject_professionals']

    def approve_professionals(self, request, queryset):
        from django.utils import timezone
        queryset.update(
            is_pending_approval=False,
            is_verified=True,
            is_active=True,
            approval_date=timezone.now(),
        )
        self.message_user(request, f'{queryset.count()} artisan(s) approuvé(s).')
    approve_professionals.short_description = '✓ Approuver les artisans sélectionnés'

    def reject_professionals(self, request, queryset):
        queryset.update(is_pending_approval=False, is_verified=False, is_active=False)
        self.message_user(request, f'{queryset.count()} artisan(s) rejeté(s).')
    reject_professionals.short_description = '✕ Rejeter les artisans sélectionnés'


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display  = ('professional', 'client', 'rating', 'is_approved', 'created_at')
    list_filter   = ('is_approved', 'rating', 'created_at')
    search_fields = ('client__username', 'professional__user__first_name', 'comment')
    actions       = ['approve_reviews', 'reject_reviews']

    def approve_reviews(self, request, queryset):
        queryset.update(is_approved=True)
        self.message_user(request, f'{queryset.count()} avis approuvé(s).')
    approve_reviews.short_description = '✓ Approuver les avis sélectionnés'

    def reject_reviews(self, request, queryset):
        queryset.update(is_approved=False)
        self.message_user(request, f'{queryset.count()} avis rejeté(s).')
    reject_reviews.short_description = '✕ Rejeter les avis sélectionnés'


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display  = ('name', 'professional', 'price', 'duration_hours')
    list_filter   = ('professional',)
    search_fields = ('name', 'professional__user__first_name')


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display  = ('title', 'client', 'professional', 'status', 'scheduled_date', 'total_price')
    list_filter   = ('status', 'scheduled_date')
    search_fields = ('title', 'client__username', 'professional__user__first_name')
    readonly_fields = ('created_at', 'updated_at')


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display  = ('professional', 'plan', 'payment_status', 'is_active', 'renewal_date')
    list_filter   = ('plan', 'payment_status', 'is_active')
    search_fields = ('professional__user__first_name', 'professional__user__last_name')
    actions       = ['mark_as_paid', 'mark_as_expired']

    def mark_as_paid(self, request, queryset):
        queryset.update(payment_status='paid', is_active=True)
        self.message_user(request, f'{queryset.count()} abonnement(s) marqué(s) payé(s).')
    mark_as_paid.short_description = '✓ Marquer comme payé'

    def mark_as_expired(self, request, queryset):
        queryset.update(payment_status='expired', is_active=False)
        self.message_user(request, f'{queryset.count()} abonnement(s) expiré(s).')
    mark_as_expired.short_description = 'Marquer comme expiré'


@admin.register(SubscriptionPlan)
class SubscriptionPlanAdmin(admin.ModelAdmin):
    list_display  = ('name', 'price', 'is_active', 'created_at')
    list_filter   = ('is_active',)
    search_fields = ('name',)
@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display  = ('recipient', 'title', 'notification_type', 'is_read', 'created_at')
    list_filter   = ('notification_type', 'is_read', 'created_at')
    search_fields = ('recipient__username', 'title', 'message')
    readonly_fields = ('created_at',)