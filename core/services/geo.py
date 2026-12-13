import math

BENGALURU_LOCALITIES = {
    'Koramangala': (12.9352, 77.6245),
    'Indiranagar': (12.9784, 77.6408),
    'HSR Layout': (12.9121, 77.6446),
    'Jayanagar': (12.9308, 77.5838),
    'JP Nagar': (12.9063, 77.5857),
    'MG Road / Central': (12.9756, 77.6066),
    'Malleshwaram': (13.0035, 77.5709),
    'Whitefield': (12.9698, 77.7500),
    'Electronic City': (12.8452, 77.6602),
    'Hebbal': (13.0358, 77.5970),
    'Yelahanka': (13.1007, 77.5963),
    'Kengeri': (12.9077, 77.4854),
}


def get_locality_choices():
    return [(name, name) for name in BENGALURU_LOCALITIES.keys()]


def get_coordinates(locality_name):
    return BENGALURU_LOCALITIES.get(locality_name, (12.9716, 77.5946))


def haversine_road_km(lat1, lon1, lat2, lon2, road_factor=1.3):
    earth_radius_km = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return round(earth_radius_km * c * road_factor, 2)


def estimate_transit_minutes(distance_km, avg_speed_kmh=20.0, dispatch_buffer_min=15):
    travel_minutes = (distance_km / avg_speed_kmh) * 60.0
    return int(math.ceil(travel_minutes + dispatch_buffer_min))
