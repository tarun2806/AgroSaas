"""Weather service — OpenWeather current conditions + forecast.

Contract:
- All public functions return a dict with "available": bool.
- NEVER returns fabricated weather values. On provider failure the result is
  {"available": False, "status": "unavailable", "reason": ...}.
- Cached entries carry "fetched_at"; callers can detect staleness. A stale
  cache entry is only served if it is younger than CACHE_TTL_SECONDS — after
  that the provider is re-queried, and failure yields unavailable (never stale
  data presented as current).
- Units: metric — temperature °C, humidity %, rainfall mm, wind m/s.
"""
import os
import json
import logging
import redis
import requests
from datetime import datetime, timezone, timedelta

logger = logging.getLogger("AgroSaaS-Weather")

CURRENT_URL = "https://api.openweathermap.org/data/2.5/weather"
FORECAST_URL = "https://api.openweathermap.org/data/2.5/forecast"
TIMEOUT = 5
CACHE_TTL_SECONDS = 1800          # 30 min
FORECAST_CACHE_TTL_SECONDS = 10800  # 3 h (forecast updates ~3-hourly)


class WeatherService:
    def __init__(self):
        self.api_key = os.getenv('OPENWEATHER_API_KEY')
        self.redis_host = os.getenv('REDIS_HOST', 'localhost')
        self.redis_port = int(os.getenv('REDIS_PORT', 6379))
        self._redis = None
        self._redis_failed = False
        self._mem_cache = {}

    # ---------- cache helpers ----------
    def _cache_client(self):
        if self._redis_failed:
            return None
        if self._redis is None:
            try:
                r = redis.StrictRedis(host=self.redis_host,
                                      port=self.redis_port,
                                      decode_responses=True,
                                      socket_connect_timeout=2)
                r.ping()
                self._redis = r
                logger.info("Connected to Redis at %s:%s", self.redis_host, self.redis_port)
            except Exception as e:
                logger.warning("Redis unavailable (%s); using in-memory cache", e)
                self._redis_failed = True
                return None
        return self._redis

    @property
    def redis(self):
        """Kept for /health status reporting."""
        return self._cache_client()

    def _cache_get(self, key):
        r = self._cache_client()
        if r is not None:
            try:
                raw = r.get(key)
                if raw:
                    return json.loads(raw)
            except Exception as e:
                logger.warning("Redis read error: %s", e)
        entry = self._mem_cache.get(key)
        if entry and datetime.now(timezone.utc) < entry['expiry']:
            return entry['data']
        return None

    def _cache_set(self, key, data, ttl):
        payload = json.dumps(data)
        r = self._cache_client()
        if r is not None:
            try:
                r.setex(key, ttl, payload)
                return
            except Exception as e:
                logger.warning("Redis write error: %s", e)
        self._mem_cache[key] = {
            'data': data,
            'expiry': datetime.now(timezone.utc) + timedelta(seconds=ttl),
        }

    # ---------- provider calls ----------
    def _request(self, url, params):
        """Returns parsed JSON dict or raises WeatherUnavailable."""
        if not self.api_key:
            raise WeatherUnavailable("OPENWEATHER_API_KEY not configured")
        try:
            resp = requests.get(url, params={**params, 'appid': self.api_key,
                                             'units': 'metric'},
                                timeout=TIMEOUT)
        except requests.RequestException as e:
            raise WeatherUnavailable(f"provider request failed: {e}")
        if resp.status_code == 429:
            raise WeatherUnavailable("provider rate limit exceeded", retryable=True)
        if resp.status_code == 401:
            raise WeatherUnavailable("provider rejected API key")
        if resp.status_code == 404:
            raise WeatherUnavailable("location not found")
        if resp.status_code != 200:
            raise WeatherUnavailable(f"provider HTTP {resp.status_code}")
        try:
            return resp.json()
        except ValueError:
            raise WeatherUnavailable("provider returned invalid JSON")

    # ---------- public API ----------
    def _geo_params(self, location, lat, lon):
        """Returns (cache_key_fragment, request params) or (None, None)."""
        if lat is not None and lon is not None:
            try:
                lat, lon = float(lat), float(lon)
            except (TypeError, ValueError):
                return None, None
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                return None, None
            return f"{lat:.3f},{lon:.3f}", {'lat': lat, 'lon': lon}
        location = (location or '').strip()
        if not location or len(location) > 100:
            return None, None
        return location.lower(), {'q': f"{location},IN"}

    def get_current(self, location=None, lat=None, lon=None):
        """Current observations. Returns dict with available=True/False."""
        frag, params = self._geo_params(location, lat, lon)
        if frag is None:
            return {"available": False, "status": "invalid_location"}
        location = frag
        key = f"weather:current:{frag}"
        cached = self._cache_get(key)
        if cached:
            return cached
        try:
            raw = self._request(CURRENT_URL, params)
        except WeatherUnavailable as e:
            logger.warning("current weather unavailable for %r: %s", location, e)
            return {"available": False, "status": "unavailable",
                    "reason": str(e), "location": location}
        main = raw.get('main') or {}
        # 'location' here is the cache fragment (lowercased name or "lat,lon")
        wind = raw.get('wind') or {}
        weather = (raw.get('weather') or [{}])[0]
        rain = raw.get('rain') or {}
        result = {
            "available": True,
            "kind": "observation",
            "location": raw.get('name', location),
            "country": (raw.get('sys') or {}).get('country'),
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "temperature_c": main.get('temp'),
            "feels_like_c": main.get('feels_like'),
            "humidity_pct": main.get('humidity'),
            "pressure_hpa": main.get('pressure'),
            "rainfall_mm": rain.get('1h'),
            "wind_speed_ms": wind.get('speed'),
            "wind_deg": wind.get('deg'),
            "condition": weather.get('description'),
            "condition_icon": weather.get('icon'),
        }
        if result["temperature_c"] is None:
            return {"available": False, "status": "unavailable",
                    "reason": "provider response missing fields",
                    "location": location}
        self._cache_set(key, result, CACHE_TTL_SECONDS)
        return result

    def get_forecast(self, location=None, days=5, lat=None, lon=None):
        """Daily-aggregated forecast (observation vs forecast clearly split)."""
        frag, params = self._geo_params(location, lat, lon)
        if frag is None:
            return {"available": False, "status": "invalid_location"}
        location = frag
        key = f"weather:forecast:{frag}"
        cached = self._cache_get(key)
        if cached:
            return cached
        try:
            raw = self._request(FORECAST_URL, {**params, 'cnt': 40})
        except WeatherUnavailable as e:
            logger.warning("forecast unavailable for %r: %s", location, e)
            return {"available": False, "status": "unavailable",
                    "reason": str(e), "location": location}
        entries = raw.get('list') or []
        if not entries:
            return {"available": False, "status": "unavailable",
                    "reason": "provider returned no forecast entries",
                    "location": location}
        daily = {}
        for e in entries:
            ts = e.get('dt')
            if not ts:
                continue
            day = datetime.fromtimestamp(ts, tz=timezone.utc).date().isoformat()
            slot = daily.setdefault(day, {
                "date": day, "temp_min_c": None, "temp_max_c": None,
                "rainfall_mm": 0.0, "humidity_pct": None, "condition": None,
            })
            main = e.get('main') or {}
            t = main.get('temp')
            tmin = main.get('temp_min')
            tmax = main.get('temp_max')
            if tmin is not None:
                slot["temp_min_c"] = tmin if slot["temp_min_c"] is None else min(slot["temp_min_c"], tmin)
            if tmax is not None:
                slot["temp_max_c"] = tmax if slot["temp_max_c"] is None else max(slot["temp_max_c"], tmax)
            if t is not None:
                slot["temp_min_c"] = t if slot["temp_min_c"] is None else min(slot["temp_min_c"], t)
                slot["temp_max_c"] = t if slot["temp_max_c"] is None else max(slot["temp_max_c"], t)
            slot["rainfall_mm"] = round(slot["rainfall_mm"] + (e.get('rain', {}) or {}).get('3h', 0.0), 2)
            slot["humidity_pct"] = main.get('humidity')
            w = (e.get('weather') or [{}])[0]
            slot["condition"] = w.get('description') or slot["condition"]
        days_list = [daily[d] for d in sorted(daily)][:days]
        result = {
            "available": True,
            "kind": "forecast",
            "location": raw.get('city', {}).get('name', location),
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "days": days_list,
        }
        self._cache_set(key, result, FORECAST_CACHE_TTL_SECONDS)
        return result


class WeatherUnavailable(Exception):
    def __init__(self, msg, retryable=False):
        super().__init__(msg)
        self.retryable = retryable


# Singleton instance
weather_service = WeatherService()
