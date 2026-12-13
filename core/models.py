from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone


class Organization(models.Model):
    ROLE_CHOICES = [
        ('DONOR', 'Food Donor (Restaurant / Bakery / Caterer)'),
        ('NGO', 'NGO / Community Organization'),
    ]
    DIETARY_CHOICES = [
        ('VEG_ONLY', 'Vegetarian Only'),
        ('VEG_AND_NON_VEG', 'Both Vegetarian & Non-Vegetarian'),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='organization')
    role = models.CharField(max_length=10, choices=ROLE_CHOICES)
    org_name = models.CharField(max_length=150)
    org_type = models.CharField(max_length=80)
    phone = models.CharField(max_length=20)
    address = models.CharField(max_length=255)
    locality = models.CharField(max_length=100)
    latitude = models.FloatField()
    longitude = models.FloatField()

    dietary_type = models.CharField(max_length=20, choices=DIETARY_CHOICES, default='VEG_AND_NON_VEG')
    min_servings = models.PositiveIntegerField(default=5)
    max_servings_capacity = models.PositiveIntegerField(default=50)
    pickup_window_start = models.TimeField()
    pickup_window_end = models.TimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.org_name} ({self.get_role_display()})"


class FoodDonation(models.Model):
    CATEGORY_CHOICES = [
        ('VEG', 'Vegetarian'),
        ('NON_VEG', 'Non-Vegetarian'),
    ]
    STORAGE_CHOICES = [
        ('HOT', 'Hot / Warm (> 60 C)'),
        ('REFRIGERATED', 'Refrigerated (< 5 C)'),
        ('ROOM_TEMP', 'Room Temperature (Bakery / Dry Items)'),
    ]
    STATUS_CHOICES = [
        ('AVAILABLE', 'Available'),
        ('REQUESTED', 'Requested by NGO'),
        ('ACCEPTED', 'Reserved / Pickup Confirmed'),
        ('COLLECTED', 'Collected (Verified)'),
        ('EXPIRED', 'Expired'),
        ('CANCELLED', 'Cancelled'),
    ]

    donor = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name='donations')
    food_title = models.CharField(max_length=150)
    food_category = models.CharField(max_length=10, choices=CATEGORY_CHOICES, default='VEG')
    storage_condition = models.CharField(max_length=15, choices=STORAGE_CHOICES, default='HOT')
    servings_count = models.PositiveIntegerField()
    packaging_notes = models.CharField(max_length=200, blank=True)
    prepared_at = models.DateTimeField()
    collection_deadline = models.DateTimeField()
    safety_confirmed = models.BooleanField(default=False)
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default='AVAILABLE')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def refresh_expiry(self, now=None):
        current_time = now or timezone.now()
        if self.status in ('AVAILABLE', 'REQUESTED') and self.collection_deadline <= current_time:
            self.status = 'EXPIRED'
            self.save(update_fields=['status'])
        return self.status

    def __str__(self):
        return f"{self.food_title} ({self.servings_count} servings) - {self.status}"


class PickupRequest(models.Model):
    REQUEST_STATUS_CHOICES = [
        ('PENDING', 'Pending Donor Confirmation'),
        ('CONFIRMED', 'Confirmed for Pickup'),
        ('DECLINED', 'Declined'),
        ('COMPLETED', 'Collection Completed'),
        ('CANCELLED', 'Cancelled'),
    ]

    donation = models.ForeignKey(FoodDonation, on_delete=models.CASCADE, related_name='pickup_requests')
    ngo = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name='pickup_requests')
    status = models.CharField(max_length=15, choices=REQUEST_STATUS_CHOICES, default='PENDING')
    match_score = models.FloatField(default=0.0)
    score_explanation = models.TextField(blank=True)
    pickup_eta_minutes = models.PositiveIntegerField(default=20)
    decline_reason = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    collected_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        unique_together = ('donation', 'ngo')

    def __str__(self):
        return f"{self.ngo.org_name} -> {self.donation.food_title} ({self.status})"
