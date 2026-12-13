"""
Утилиты для расчёта доставки через геокодирование адреса.
Использует DaData API: https://dadata.ru/api/
"""
import os
import math
import requests
from django.conf import settings


# === Координаты склада (площадь Стачек, 5, Санкт-Петербург) ===
WAREHOUSE_LAT = 59.901459
WAREHOUSE_LON = 30.272354

# === Тарифы: Курьер ===
BASE_DELIVERY_FEE = 300
PRICE_PER_KM = 15
MAX_DELIVERY_DISTANCE = 100

# === Тарифы: Почта России ===
POST_BASE_FEE = 400
POST_COD_FEE_PERCENT = 3

# === Радиус поиска отделений Почты (метры) ===
POST_OFFICE_RADIUS = 10000

# === Город по умолчанию ===
DEFAULT_CITY = 'Санкт-Петербург'


def geocode_address(address):
    """Превращает адрес в координаты через DaData Clean API."""
    api_key = os.getenv('DADATA_API_KEY', getattr(settings, 'DADATA_API_KEY', ''))
    if not api_key:
        print("DaData: DADATA_API_KEY не задан")
        return None

    url = 'https://cleaner.dadata.ru/api/v1/clean/address'
    headers = {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        'Authorization': f'Token {api_key}',
    }
    secret = os.getenv('DADATA_SECRET', '')
    if secret:
        headers['X-Secret'] = secret

    try:
        response = requests.post(url, headers=headers, json=[address], timeout=5)
        response.raise_for_status()
        data = response.json()

        if not data or not isinstance(data, list):
            return None

        result = data[0]
        lat = result.get('geo_lat')
        lon = result.get('geo_lon')

        if lat is None or lon is None:
            return None

        return {
            'lat': float(lat),
            'lon': float(lon),
            'clean_address': result.get('result', address),
            'postal_code': result.get('postal_code'),
        }
    except Exception as e:
        print(f"DaData error: {e}")
        return None


def haversine_distance(lat1, lon1, lat2, lon2):
    """Расстояние между двумя точками по формуле гаверсинуса (в км)."""
    R = 6371
    lat1_rad = math.radians(float(lat1))
    lat2_rad = math.radians(float(lat2))
    dlat = math.radians(float(lat2) - float(lat1))
    dlon = math.radians(float(lon2) - float(lon1))

    a = (math.sin(dlat / 2) ** 2 +
         math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlon / 2) ** 2)
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


def calculate_courier_price(distance_km):
    """Стоимость курьерской доставки по Питеру."""
    try:
        distance = float(distance_km)
    except (TypeError, ValueError):
        distance = 0

    if distance < 0:
        distance = 0

    if distance > MAX_DELIVERY_DISTANCE:
        return {
            'distance': distance,
            'delivery_price': 0,
            'error': f'Курьер возит только в пределах {MAX_DELIVERY_DISTANCE} км от склада',
        }

    return {
        'distance': round(distance, 2),
        'delivery_price': round(BASE_DELIVERY_FEE + PRICE_PER_KM * distance, 2),
        'error': None,
    }


def calculate_post_price():
    """Стоимость доставки Почтой России."""
    return {
        'distance': 0,
        'delivery_price': POST_BASE_FEE,
        'error': None,
    }


def calculate_delivery_from_coords(lat, lon):
    """Считает курьерскую доставку по координатам клиента."""
    try:
        lat = float(lat)
        lon = float(lon)
    except (TypeError, ValueError):
        return {'distance': 0, 'delivery_price': 0, 'lat': None, 'lon': None, 'error': 'Некорректные координаты'}

    distance = haversine_distance(WAREHOUSE_LAT, WAREHOUSE_LON, lat, lon)
    print(f"[DELIVERY] Склад: ({WAREHOUSE_LAT}, {WAREHOUSE_LON})")
    print(f"[DELIVERY] Клиент: ({lat}, {lon})")
    print(f"[DELIVERY] Расстояние: {distance:.4f} км")

    result = calculate_courier_price(distance)
    result['lat'] = lat
    result['lon'] = lon
    return result


def calculate_delivery_from_address(address):
    """Считает курьерскую доставку по адресу."""
    geo = geocode_address(address)
    if not geo:
        return {
            'distance': 0, 'delivery_price': 0,
            'clean_address': address, 'lat': None, 'lon': None,
            'error': 'Не удалось определить адрес. Проверьте правильность написания.',
        }

    result = calculate_delivery_from_coords(geo['lat'], geo['lon'])
    result['clean_address'] = geo['clean_address']
    result['postal_code'] = geo.get('postal_code')
    return result


def suggest_addresses(query, city=DEFAULT_CITY):
    """Возвращает подсказки адресов из DaData Suggestions API."""
    api_key = os.getenv('DADATA_API_KEY', getattr(settings, 'DADATA_API_KEY', ''))
    if not api_key:
        return []

    url = 'https://suggestions.dadata.ru/suggestions/api/4_1/rs/suggest/address'
    headers = {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        'Authorization': f'Token {api_key}',
    }

    payload = {
        'query': query,
        'count': 10,
    }

    if city:
        payload['locations'] = [
            {'city': city},
            {'region': 'Ленинградская'},
        ]

    try:
        response = requests.post(url, headers=headers, json=payload, timeout=5)
        response.raise_for_status()
        data = response.json()

        suggestions = []
        for item in data.get('suggestions', []):
            suggestions.append({
                'value': item.get('value', ''),
                'lat': item.get('data', {}).get('geo_lat'),
                'lon': item.get('data', {}).get('geo_lon'),
            })
        return suggestions
    except Exception as e:
        print(f"DaData suggest error: {e}")
        return []


def suggest_postal_offices(query):
    """Подсказки отделений Почты России по текстовому запросу (DaData)."""
    api_key = os.getenv('DADATA_API_KEY', getattr(settings, 'DADATA_API_KEY', ''))
    if not api_key:
        return []

    url = 'https://suggestions.dadata.ru/suggestions/api/4_1/rs/suggest/postal_unit'
    headers = {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        'Authorization': f'Token {api_key}',
    }

    try:
        response = requests.post(url, headers=headers, json={'query': query, 'count': 20}, timeout=5)
        response.raise_for_status()
        data = response.json()

        offices = []
        for item in data.get('suggestions', []):
            d = item.get('data', {})
            lat = d.get('geo_lat')
            lon = d.get('geo_lon')
            if lat is None or lon is None:
                continue
            offices.append({
                'value': item.get('value', ''),
                'postal_code': d.get('postal_code') or '',
                'address': d.get('address_str', item.get('value', '')),
                'lat': float(lat),
                'lon': float(lon),
                'is_closed': d.get('is_closed', False),
            })
        return offices
    except Exception as e:
        print(f"DaData postal office suggest error: {e}")
        return []


def geolocate_postal_offices(lat, lon, radius=POST_OFFICE_RADIUS):
    """Ближайшие отделения Почты России к координатам (DaData)."""
    api_key = os.getenv('DADATA_API_KEY', getattr(settings, 'DADATA_API_KEY', ''))
    if not api_key:
        return []

    url = 'https://suggestions.dadata.ru/suggestions/api/4_1/rs/geolocate/postal_unit'
    headers = {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        'Authorization': f'Token {api_key}',
    }
    payload = {
        'lat': float(lat),
        'lon': float(lon),
        'radius_meters': radius,
        'count': 20,
    }

    try:
        response = requests.post(url, headers=headers, json=payload, timeout=5)
        response.raise_for_status()
        data = response.json()

        offices = []
        for item in data.get('suggestions', []):
            d = item.get('data', {})
            lat_o = d.get('geo_lat')
            lon_o = d.get('geo_lon')
            if lat_o is None or lon_o is None:
                continue
            offices.append({
                'value': item.get('value', ''),
                'postal_code': d.get('postal_code') or '',
                'address': d.get('address_str', item.get('value', '')),
                'lat': float(lat_o),
                'lon': float(lon_o),
                'is_closed': d.get('is_closed', False),
            })
        return offices
    except Exception as e:
        print(f"DaData geolocate postal office error: {e}")
        return []