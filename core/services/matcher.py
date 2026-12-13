from datetime import timedelta
from django.utils import timezone
from .geo import haversine_road_km, estimate_transit_minutes


def _is_within_operating_window(check_time, window_start, window_end):
    if window_start <= window_end:
        return window_start <= check_time <= window_end
    return check_time >= window_start or check_time <= window_end


def evaluate_match(donation, ngo, now=None):
    current_time = now or timezone.now()

    # Stage 1: Hard Eligibility Filter
    if ngo.role != 'NGO':
        return None
    if donation.status not in ('AVAILABLE', 'REQUESTED'):
        return None
    if donation.collection_deadline <= current_time:
        return None
    if donation.food_category == 'NON_VEG' and ngo.dietary_type == 'VEG_ONLY':
        return None
    if ngo.max_servings_capacity < (donation.servings_count * 0.5):
        return None

    distance_km = haversine_road_km(
        donation.donor.latitude,
        donation.donor.longitude,
        ngo.latitude,
        ngo.longitude,
    )
    transit_minutes = estimate_transit_minutes(distance_km)
    estimated_arrival = current_time + timedelta(minutes=transit_minutes)

    if estimated_arrival > donation.collection_deadline:
        return None

    local_arrival_time = timezone.localtime(estimated_arrival).time()
    if not _is_within_operating_window(
        local_arrival_time, ngo.pickup_window_start, ngo.pickup_window_end
    ):
        return None

    # Stage 2: Soft Weighted Ranking (0-100)
    distance_score = max(0.0, min(100.0, 100.0 - (distance_km * 6.0)))

    if ngo.max_servings_capacity >= donation.servings_count:
        capacity_score = 100.0
        capacity_note = f"full capacity ({ngo.max_servings_capacity} max)"
    else:
        ratio = ngo.max_servings_capacity / float(donation.servings_count)
        capacity_score = round(ratio * 100.0, 1)
        capacity_note = f"partial capacity ({ngo.max_servings_capacity}/{donation.servings_count} servings)"

    buffer_minutes = (donation.collection_deadline - estimated_arrival).total_seconds() / 60.0
    timing_score = max(20.0, min(100.0, (buffer_minutes / 90.0) * 100.0))
    food_score = 100.0 if (donation.food_category == 'VEG' or ngo.dietary_type == 'VEG_AND_NON_VEG') else 80.0

    final_score = round(
        (0.30 * distance_score)
        + (0.30 * capacity_score)
        + (0.25 * timing_score)
        + (0.15 * food_score),
        1,
    )

    explanation = (
        f"{distance_km} km away (~{transit_minutes} min arrival), "
        f"{capacity_note}, {int(buffer_minutes)} min spare buffer before deadline, "
        f"accepts {donation.get_food_category_display().lower()} food."
    )

    return {
        'donation': donation,
        'ngo': ngo,
        'final_score': final_score,
        'distance_km': distance_km,
        'transit_minutes': transit_minutes,
        'buffer_minutes': int(buffer_minutes),
        'distance_score': round(distance_score, 1),
        'capacity_score': round(capacity_score, 1),
        'timing_score': round(timing_score, 1),
        'food_score': round(food_score, 1),
        'explanation': explanation,
    }


def rank_ngos_for_donation(donation, ngos_queryset, now=None):
    matches = [m for ngo in ngos_queryset if (m := evaluate_match(donation, ngo, now=now)) is not None]
    matches.sort(key=lambda item: item['final_score'], reverse=True)
    return matches


def rank_donations_for_ngo(ngo, donations_queryset, now=None):
    matches = [m for d in donations_queryset if (m := evaluate_match(d, ngo, now=now)) is not None]
    matches.sort(key=lambda item: item['final_score'], reverse=True)
    return matches
