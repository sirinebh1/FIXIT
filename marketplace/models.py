from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, MaxValueValidator


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    icon = models.CharField(max_length=50, default='wrench')
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "Categories"
        ordering = ['name']

    def __str__(self):
        return self.name

    @property
    def professional_count(self):
        return self.professionals.count()


class Professional(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='professional')
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, related_name='professionals')
    bio = models.TextField(blank=True)
    location = models.CharField(max_length=255)
    phone = models.CharField(max_length=20, blank=True)
    profile_image = models.ImageField(upload_to='profiles/', null=True, blank=True)
    rating = models.FloatField(default=5.0, validators=[MinValueValidator(0), MaxValueValidator(5)])
    review_count = models.IntegerField(default=0)
    is_verified = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    # Approbation admin
    is_pending_approval = models.BooleanField(default=True)
    approval_date = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-rating', '-review_count']

    def __str__(self):
        return f"{self.user.get_full_name()} - {self.category.name if self.category else 'N/A'}"

    @property
    def name(self):
        return self.user.get_full_name() or self.user.username

    @property
    def profession(self):
        return self.category.name if self.category else "Professional"


class Review(models.Model):
    professional = models.ForeignKey(Professional, on_delete=models.CASCADE, related_name='reviews')
    client = models.ForeignKey(User, on_delete=models.CASCADE)
    rating = models.IntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.TextField()
    # Modération admin : None = en attente, True = approuvé, False = rejeté
    is_approved = models.BooleanField(null=True, blank=True, default=None)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        unique_together = ('professional', 'client')

    def __str__(self):
        return f"Review for {self.professional.name} by {self.client.username} - {self.rating}★"

    @property
    def status(self):
        if self.is_approved is None:
            return 'pending'
        return 'approved' if self.is_approved else 'rejected'


class Service(models.Model):
    professional = models.ForeignKey(Professional, on_delete=models.CASCADE, related_name='services')
    name = models.CharField(max_length=200)
    description = models.TextField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    duration_hours = models.IntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f"{self.name} - {self.professional.name}"


class Booking(models.Model):
    STATUS_CHOICES = [
        ('pending', 'En attente'),
        ('confirmed', 'Confirmée'),
        ('in_progress', 'En cours'),
        ('completed', 'Terminée'),
        ('cancelled', 'Annulée'),
    ]

    client = models.ForeignKey(User, on_delete=models.CASCADE, related_name='bookings_as_client')
    professional = models.ForeignKey(Professional, on_delete=models.CASCADE, related_name='bookings')
    service = models.ForeignKey(Service, on_delete=models.SET_NULL, null=True, blank=True)
    title = models.CharField(max_length=200)
    description = models.TextField()
    scheduled_date = models.DateTimeField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    total_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Booking: {self.title} - {self.client.username} -> {self.professional.name}"


class Message(models.Model):
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_messages')
    receiver = models.ForeignKey(User, on_delete=models.CASCADE, related_name='received_messages')
    content = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"Message from {self.sender.username} to {self.receiver.username}"


class Subscription(models.Model):
    """Abonnement actif d'un professionnel"""
    PLAN_CHOICES = [
        ('free',    'Gratuit'),
        ('basic',   'Basique'),
        ('pro',     'Pro'),
        ('premium', 'Premium'),
    ]
    PAYMENT_STATUS_CHOICES = [
        ('pending', 'En attente'),
        ('paid',    'Payé'),
        ('expired', 'Expiré'),
    ]

    professional   = models.OneToOneField(Professional, on_delete=models.CASCADE, related_name='subscription')
    plan           = models.CharField(max_length=20, choices=PLAN_CHOICES, default='free')
    start_date     = models.DateTimeField(auto_now_add=True)
    renewal_date   = models.DateField()
    is_active      = models.BooleanField(default=True)
    payment_status = models.CharField(max_length=20, choices=PAYMENT_STATUS_CHOICES, default='pending')

    class Meta:
        verbose_name = "Abonnement"
        ordering = ['-start_date']

    def __str__(self):
        return f"{self.professional.name} - {self.get_plan_display()}"


class SubscriptionPlan(models.Model):
    """Plans tarifaires configurés par l'admin"""
    name        = models.CharField(max_length=100, unique=True)
    price       = models.DecimalField(max_digits=8, decimal_places=2, help_text="Prix mensuel en DT")
    description = models.CharField(max_length=255, blank=True)
    features    = models.TextField(blank=True, help_text="Une fonctionnalité par ligne")
    is_active   = models.BooleanField(default=True)
    created_at  = models.DateTimeField(auto_now_add=True)
    updated_at  = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['price']
        verbose_name = "Plan tarifaire"
        verbose_name_plural = "Plans tarifaires"

    def __str__(self):
        return f"{self.name} – {self.price}DT/mois"

    @property
    def features_list(self):
        return [f.strip() for f in self.features.splitlines() if f.strip()]


class Availability(models.Model):
    """Disponibilités du professionnel"""
    DAY_CHOICES = [
        (0, 'Lundi'),
        (1, 'Mardi'),
        (2, 'Mercredi'),
        (3, 'Jeudi'),
        (4, 'Vendredi'),
        (5, 'Samedi'),
        (6, 'Dimanche'),
    ]

    professional = models.ForeignKey(Professional, on_delete=models.CASCADE, related_name='availabilities')
    day_of_week  = models.IntegerField(choices=DAY_CHOICES)
    start_time   = models.TimeField()
    end_time     = models.TimeField()
    is_available = models.BooleanField(default=True)

    class Meta:
        unique_together = ('professional', 'day_of_week', 'start_time', 'end_time')
        ordering = ['day_of_week', 'start_time']

    def __str__(self):
        return f"{self.professional.name} - {self.get_day_of_week_display()}"
class Notification(models.Model):
    """Notifications pour les utilisateurs"""
    NOTIFICATION_TYPES = [
        ('booking_accepted', 'Réservation acceptée'),
        ('booking_rejected', 'Réservation rejetée'),
        ('booking_completed', 'Réservation terminée'),
        ('review_approved', 'Avis approuvé'),
        ('review_rejected', 'Avis rejeté'),
        ('message', 'Nouveau message'),
        ('subscription', 'Abonnement'),
    ]
    
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    notification_type = models.CharField(max_length=50, choices=NOTIFICATION_TYPES)
    title = models.CharField(max_length=200)
    message = models.TextField()
    booking = models.ForeignKey(Booking, on_delete=models.SET_NULL, null=True, blank=True)
    review = models.ForeignKey(Review, on_delete=models.SET_NULL, null=True, blank=True)
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_notifications', null=True, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.title} - {self.recipient.username}"