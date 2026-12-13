from datetime import time, timedelta
from django.test import TestCase
from django.contrib.auth.models import User
from django.utils import timezone
from core.models import Organization, FoodDonation
from core.services.geo import get_coordinates
from core.services.matcher import evaluate_match, rank_ngos_for_donation


class MatcherEngineTests(TestCase):
    def setUp(self):
        # Set 7:00 PM in local IST (Asia/Kolkata), not UTC
        self.fixed_now = timezone.localtime(timezone.now()).replace(
            hour=19, minute=0, second=0, microsecond=0
        )

        donor_user = User.objects.create_user('test_donor', password='pwd')
        lat, lon = get_coordinates('Koramangala')
        self.donor = Organization.objects.create(
            user=donor_user,
            role='DONOR',
            org_name='Koramangala Kitchen',
            org_type='Restaurant',
            phone='9999999991',
            address='Koramangala',
            locality='Koramangala',
            latitude=lat,
            longitude=lon,
            dietary_type='VEG_AND_NON_VEG',
            max_servings_capacity=50,
            pickup_window_start=time(10, 0),
            pickup_window_end=time(23, 0),
        )

        u1 = User.objects.create_user('ngo_near', password='pwd')
        self.ngo_near = Organization.objects.create(
            user=u1,
            role='NGO',
            org_name='Near All-Food NGO',
            org_type='Shelter',
            phone='9999999992',
            address='Koramangala',
            locality='Koramangala',
            latitude=lat,
            longitude=lon,
            dietary_type='VEG_AND_NON_VEG',
            max_servings_capacity=40,
            pickup_window_start=time(8, 0),
            pickup_window_end=time(23, 0),
        )

        u2 = User.objects.create_user('ngo_veg', password='pwd')
        self.ngo_veg_only = Organization.objects.create(
            user=u2,
            role='NGO',
            org_name='Veg Only Trust',
            org_type='Kitchen',
            phone='9999999993',
            address='HSR Layout',
            locality='HSR Layout',
            latitude=12.9121,
            longitude=77.6446,
            dietary_type='VEG_ONLY',
            max_servings_capacity=40,
            pickup_window_start=time(8, 0),
            pickup_window_end=time(23, 0),
        )

    def test_non_veg_excludes_veg_only_ngo(self):
        donation = FoodDonation.objects.create(
            donor=self.donor,
            food_title='Chicken Curry',
            food_category='NON_VEG',
            storage_condition='HOT',
            servings_count=25,
            prepared_at=self.fixed_now - timedelta(minutes=30),
            collection_deadline=self.fixed_now + timedelta(hours=2),
            safety_confirmed=True,
        )
        ranked = rank_ngos_for_donation(
            donation, Organization.objects.filter(role='NGO'), now=self.fixed_now
        )
        matched_orgs = [item['ngo'] for item in ranked]
        self.assertIn(self.ngo_near, matched_orgs)
        self.assertNotIn(self.ngo_veg_only, matched_orgs)

    def test_expired_donation_returns_none(self):
        expired = FoodDonation.objects.create(
            donor=self.donor,
            food_title='Old Rice',
            food_category='VEG',
            storage_condition='HOT',
            servings_count=20,
            prepared_at=self.fixed_now - timedelta(hours=5),
            collection_deadline=self.fixed_now - timedelta(minutes=5),
            safety_confirmed=True,
        )
        self.assertIsNone(evaluate_match(expired, self.ngo_near, now=self.fixed_now))

    def test_closed_ngo_operating_window_returns_none(self):
        late_night = self.fixed_now.replace(hour=23, minute=30)
        donation = FoodDonation.objects.create(
            donor=self.donor,
            food_title='Late Night Pulao',
            food_category='VEG',
            storage_condition='HOT',
            servings_count=20,
            prepared_at=late_night - timedelta(minutes=15),
            collection_deadline=late_night + timedelta(hours=2),
            safety_confirmed=True,
        )
        self.assertIsNone(evaluate_match(donation, self.ngo_near, now=late_night))