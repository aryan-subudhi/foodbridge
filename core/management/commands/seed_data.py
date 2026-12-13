from datetime import time, timedelta
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.utils import timezone
from core.models import Organization, FoodDonation, PickupRequest
from core.services.geo import get_coordinates


class Command(BaseCommand):
    help = "Seeds realistic Bengaluru restaurants, NGOs, and sample food donations."

    def handle(self, *args, **kwargs):
        now = timezone.now()
        if not User.objects.filter(username='admin').exists():
            User.objects.create_superuser('admin', 'admin@foodbridge.local', 'admin123')

        donors_spec = [
            ('donor1', 'Spice Route Bistro', 'Restaurant', '9845011101', 'Koramangala', 'VEG_AND_NON_VEG', 60, time(10, 0), time(23, 30)),
            ('donor2', 'Green Leaf Pure Veg', 'Restaurant', '9845011102', 'Jayanagar', 'VEG_ONLY', 80, time(9, 0), time(22, 30)),
            ('donor3', 'Crust & Crumb Bakery', 'Bakery', '9845011103', 'Indiranagar', 'VEG_ONLY', 40, time(8, 0), time(22, 0)),
        ]
        donors = []
        for uname, name, otype, phone, loc, diet, cap, start, end in donors_spec:
            user, _ = User.objects.get_or_create(username=uname, defaults={'email': f'{uname}@demo.com'})
            user.set_password('demo1234')
            user.save()
            lat, lon = get_coordinates(loc)
            org, _ = Organization.objects.update_or_create(
                user=user,
                defaults={
                    'role': 'DONOR', 'org_name': name, 'org_type': otype, 'phone': phone,
                    'address': f'12th Main, {loc}, Bengaluru', 'locality': loc,
                    'latitude': lat, 'longitude': lon, 'dietary_type': diet,
                    'min_servings': 5, 'max_servings_capacity': cap,
                    'pickup_window_start': start, 'pickup_window_end': end,
                },
            )
            donors.append(org)

        ngos_spec = [
            ('ngo1', 'Asha Community Kitchen', 'Community Kitchen', '9845022201', 'Koramangala', 'VEG_AND_NON_VEG', 50, time(0, 0), time(23, 59)),
            ('ngo2', 'Karuna Seva Shelter', 'Shelter Home', '9845022202', 'HSR Layout', 'VEG_ONLY', 40, time(0, 0), time(23, 59)),
            ('ngo3', 'Hope Plate Foundation', 'Food Rescue NGO', '9845022203', 'Indiranagar', 'VEG_AND_NON_VEG', 100, time(0, 0), time(23, 59)),
            ('ngo4', 'Whitefield Care Trust', 'Community Center', '9845022204', 'Whitefield', 'VEG_ONLY', 60, time(8, 0), time(21, 0)),
        ]
        ngos = []
        for uname, name, otype, phone, loc, diet, cap, start, end in ngos_spec:
            user, _ = User.objects.get_or_create(username=uname, defaults={'email': f'{uname}@demo.com'})
            user.set_password('demo1234')
            user.save()
            lat, lon = get_coordinates(loc)
            org, _ = Organization.objects.update_or_create(
                user=user,
                defaults={
                    'role': 'NGO', 'org_name': name, 'org_type': otype, 'phone': phone,
                    'address': f'4th Cross, {loc}, Bengaluru', 'locality': loc,
                    'latitude': lat, 'longitude': lon, 'dietary_type': diet,
                    'min_servings': 10, 'max_servings_capacity': cap,
                    'pickup_window_start': start, 'pickup_window_end': end,
                },
            )
            ngos.append(org)

        if not FoodDonation.objects.exists():
            FoodDonation.objects.create(
                donor=donors[0], food_title='Chicken Biryani & Raita Packs', food_category='NON_VEG',
                storage_condition='HOT', servings_count=30, packaging_notes='30 sealed foil boxes',
                prepared_at=now - timedelta(minutes=45), collection_deadline=now + timedelta(hours=3),
                safety_confirmed=True, status='AVAILABLE',
            )
            FoodDonation.objects.create(
                donor=donors[1], food_title='Steamed Rice, Sambar & Poriyal', food_category='VEG',
                storage_condition='HOT', servings_count=35, packaging_notes='3 stainless containers',
                prepared_at=now - timedelta(minutes=30), collection_deadline=now + timedelta(hours=3, minutes=30),
                safety_confirmed=True, status='AVAILABLE',
            )
            done = FoodDonation.objects.create(
                donor=donors[2], food_title='Whole Wheat Bread & Buns', food_category='VEG',
                storage_condition='ROOM_TEMP', servings_count=25, packaging_notes='2 bakery crates',
                prepared_at=now - timedelta(hours=5), collection_deadline=now - timedelta(hours=1),
                safety_confirmed=True, status='COLLECTED',
            )
            PickupRequest.objects.create(
                donation=done, ngo=ngos[2], status='COMPLETED', match_score=94.5,
                score_explanation='0.0 km away (~15 min arrival), full capacity (100 max), accepts vegetarian food.',
                pickup_eta_minutes=15, collected_at=now - timedelta(hours=2),
            )
        self.stdout.write(self.style.SUCCESS("Seeded FoodBridge demo accounts & donations successfully!"))
