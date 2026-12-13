from datetime import time, timedelta
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.db import transaction
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import UserRegisterForm, OrganizationForm, FoodDonationForm
from .models import Organization, FoodDonation, PickupRequest
from .services.matcher import evaluate_match, rank_ngos_for_donation, rank_donations_for_ngo


def _sync_expiries():
    now = timezone.now()
    for donation in FoodDonation.objects.filter(status__in=['AVAILABLE', 'REQUESTED']):
        donation.refresh_expiry(now=now)


def home(request):
    _sync_expiries()
    collected_servings = (
        FoodDonation.objects.filter(status='COLLECTED').aggregate(total=Sum('servings_count'))['total'] or 0
    )
    active_listings = FoodDonation.objects.filter(status__in=['AVAILABLE', 'REQUESTED']).count()
    ngo_count = Organization.objects.filter(role='NGO').count()
    return render(request, 'core/home.html', {
        'collected_servings': collected_servings,
        'active_listings': active_listings,
        'ngo_count': ngo_count,
    })


def register_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    if request.method == 'POST':
        form = UserRegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, "Account created! Complete your organization profile.")
            return redirect('profile_setup')
    else:
        form = UserRegisterForm()
    return render(request, 'core/register.html', {'form': form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    form = AuthenticationForm(request, data=request.POST or None)
    for field in form.fields.values():
        field.widget.attrs['class'] = 'form-control'
    if request.method == 'POST' and form.is_valid():
        login(request, form.get_user())
        return redirect('dashboard')
    return render(request, 'core/login.html', {'form': form})


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, "Logged out.")
    return redirect('home')


@login_required
def profile_setup(request):
    existing_org = getattr(request.user, 'organization', None)
    if request.method == 'POST':
        form = OrganizationForm(request.POST, instance=existing_org)
        if form.is_valid():
            org = form.save(commit=False)
            org.user = request.user
            org.save()
            messages.success(request, "Organization profile saved!")
            return redirect('dashboard')
    else:
        initial = {} if existing_org else {
            'min_servings': 5,
            'max_servings_capacity': 40,
            'pickup_window_start': time(9, 0),
            'pickup_window_end': time(23, 0),
        }
        form = OrganizationForm(instance=existing_org, initial=initial)
    return render(request, 'core/profile_setup.html', {'form': form})


@login_required
def dashboard(request):
    org = getattr(request.user, 'organization', None)
    if not org:
        return redirect('profile_setup')

    _sync_expiries()
    now = timezone.now()

    if org.role == 'DONOR':
        donations = list(FoodDonation.objects.filter(donor=org).prefetch_related('pickup_requests__ngo'))
        all_ngos = Organization.objects.filter(role='NGO')
        for d in donations:
            d.top_matches = rank_ngos_for_donation(d, all_ngos, now=now)[:3] if d.status in ('AVAILABLE', 'REQUESTED') else []
            d.confirmed_req = next((r for r in d.pickup_requests.all() if r.status in ('CONFIRMED', 'COMPLETED')), None)
        return render(request, 'core/donor_dashboard.html', {'org': org, 'donations': donations})

    active_donations = FoodDonation.objects.filter(status__in=['AVAILABLE', 'REQUESTED']).select_related('donor')
    my_requests = list(PickupRequest.objects.filter(ngo=org).select_related('donation__donor'))
    req_by_donation = {r.donation_id: r for r in my_requests}

    ranked_matches = rank_donations_for_ngo(org, active_donations, now=now)
    for item in ranked_matches:
        item['existing_request'] = req_by_donation.get(item['donation'].id)

    return render(request, 'core/ngo_dashboard.html', {
        'org': org,
        'ranked_matches': ranked_matches,
        'my_requests': my_requests,
    })


@login_required
def create_donation(request):
    org = getattr(request.user, 'organization', None)
    if not org or org.role != 'DONOR':
        messages.error(request, "Only Food Donors can post listings.")
        return redirect('dashboard')

    if request.method == 'POST':
        form = FoodDonationForm(request.POST)
        if form.is_valid():
            donation = form.save(commit=False)
            donation.donor = org
            donation.save()
            messages.success(request, f"Listed '{donation.food_title}'! Top matching NGOs ranked.")
            return redirect('dashboard')
    else:
        now_local = timezone.localtime(timezone.now())
        form = FoodDonationForm(initial={
            'prepared_at': (now_local - timedelta(minutes=30)).strftime('%Y-%m-%dT%H:%M'),
            'collection_deadline': (now_local + timedelta(hours=3)).strftime('%Y-%m-%dT%H:%M'),
        })
    return render(request, 'core/create_donation.html', {'form': form, 'org': org})


@login_required
@require_POST
def request_pickup(request, donation_id):
    org = getattr(request.user, 'organization', None)
    if not org or org.role != 'NGO':
        return redirect('dashboard')

    donation = get_object_or_404(FoodDonation, id=donation_id)
    donation.refresh_expiry()
    if donation.status not in ('AVAILABLE', 'REQUESTED'):
        messages.warning(request, "Listing is no longer available.")
        return redirect('dashboard')

    match_info = evaluate_match(donation, org)
    if not match_info:
        messages.error(request, "Your NGO does not meet dietary, capacity, or timing rules for this listing.")
        return redirect('dashboard')

    pickup_req, created = PickupRequest.objects.get_or_create(
        donation=donation,
        ngo=org,
        defaults={
            'status': 'PENDING',
            'match_score': match_info['final_score'],
            'score_explanation': match_info['explanation'],
            'pickup_eta_minutes': match_info['transit_minutes'],
        },
    )
    if created:
        if donation.status == 'AVAILABLE':
            donation.status = 'REQUESTED'
            donation.save(update_fields=['status'])
        messages.success(request, f"Pickup requested (Match Score: {match_info['final_score']}/100).")
    return redirect('dashboard')


@login_required
@require_POST
def confirm_request(request, request_id):
    org = getattr(request.user, 'organization', None)
    pickup_req = get_object_or_404(PickupRequest, id=request_id, donation__donor=org)

    with transaction.atomic():
        donation = FoodDonation.objects.select_for_update().get(id=pickup_req.donation_id)
        if donation.status not in ('AVAILABLE', 'REQUESTED'):
            messages.warning(request, "Already assigned or closed.")
            return redirect('dashboard')

        pickup_req.status = 'CONFIRMED'
        pickup_req.save(update_fields=['status'])

        PickupRequest.objects.filter(donation=donation, status='PENDING').exclude(id=pickup_req.id).update(
            status='DECLINED', decline_reason='Assigned to another NGO'
        )
        donation.status = 'ACCEPTED'
        donation.save(update_fields=['status'])

    messages.success(request, f"Confirmed pickup with {pickup_req.ngo.org_name} ({pickup_req.ngo.phone}).")
    return redirect('dashboard')


@login_required
@require_POST
def decline_request(request, request_id):
    org = getattr(request.user, 'organization', None)
    pickup_req = get_object_or_404(PickupRequest, id=request_id, donation__donor=org)
    if pickup_req.status == 'PENDING':
        pickup_req.status = 'DECLINED'
        pickup_req.decline_reason = request.POST.get('decline_reason', '').strip() or 'Declined by donor'
        pickup_req.save(update_fields=['status', 'decline_reason'])
        donation = pickup_req.donation
        if not donation.pickup_requests.filter(status='PENDING').exists() and donation.status == 'REQUESTED':
            donation.status = 'AVAILABLE'
            donation.save(update_fields=['status'])
        messages.info(request, f"Declined {pickup_req.ngo.org_name}.")
    return redirect('dashboard')


@login_required
@require_POST
def mark_collected(request, request_id):
    org = getattr(request.user, 'organization', None)
    pickup_req = get_object_or_404(PickupRequest, id=request_id)
    if org in (pickup_req.donation.donor, pickup_req.ngo) and pickup_req.status == 'CONFIRMED':
        with transaction.atomic():
            pickup_req.status = 'COMPLETED'
            pickup_req.collected_at = timezone.now()
            pickup_req.save(update_fields=['status', 'collected_at'])
            donation = pickup_req.donation
            donation.status = 'COLLECTED'
            donation.save(update_fields=['status'])
        messages.success(request, f"Verified! {donation.servings_count} meals added to impact metrics.")
    return redirect('dashboard')


@login_required
@require_POST
def cancel_donation(request, donation_id):
    org = getattr(request.user, 'organization', None)
    donation = get_object_or_404(FoodDonation, id=donation_id, donor=org)
    if donation.status in ('AVAILABLE', 'REQUESTED'):
        donation.status = 'CANCELLED'
        donation.save(update_fields=['status'])
        donation.pickup_requests.filter(status='PENDING').update(status='CANCELLED', decline_reason='Cancelled by donor')
        messages.info(request, "Listing cancelled.")
    return redirect('dashboard')


def impact_view(request):
    _sync_expiries()
    collected_qs = FoodDonation.objects.filter(status='COLLECTED')
    accepted_qs = FoodDonation.objects.filter(status='ACCEPTED')
    active_qs = FoodDonation.objects.filter(status__in=['AVAILABLE', 'REQUESTED'])
    expired_qs = FoodDonation.objects.filter(status='EXPIRED')

    return render(request, 'core/impact.html', {
        'collected_servings': collected_qs.aggregate(t=Sum('servings_count'))['t'] or 0,
        'accepted_servings': accepted_qs.aggregate(t=Sum('servings_count'))['t'] or 0,
        'active_servings': active_qs.aggregate(t=Sum('servings_count'))['t'] or 0,
        'expired_servings': expired_qs.aggregate(t=Sum('servings_count'))['t'] or 0,
        'total_posted': FoodDonation.objects.count(),
        'total_collected_batches': collected_qs.count(),
        'donors_count': Organization.objects.filter(role='DONOR').count(),
        'ngos_count': Organization.objects.filter(role='NGO').count(),
        'recent_verified': PickupRequest.objects.filter(status='COMPLETED').select_related('donation__donor', 'ngo')[:10],
    })
