from django.contrib import admin
from .models import Organization, FoodDonation, PickupRequest


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = ('org_name', 'role', 'locality', 'dietary_type', 'max_servings_capacity')
    list_filter = ('role', 'dietary_type', 'locality')
    search_fields = ('org_name', 'locality', 'phone')


@admin.register(FoodDonation)
class FoodDonationAdmin(admin.ModelAdmin):
    list_display = ('food_title', 'donor', 'food_category', 'servings_count', 'status', 'collection_deadline')
    list_filter = ('status', 'food_category', 'storage_condition')
    search_fields = ('food_title', 'donor__org_name')


@admin.register(PickupRequest)
class PickupRequestAdmin(admin.ModelAdmin):
    list_display = ('donation', 'ngo', 'status', 'match_score', 'created_at')
    list_filter = ('status',)
