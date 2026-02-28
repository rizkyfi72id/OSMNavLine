"""
Fixed Flask API with TomTom Traffic and Yelp POI Integration
Includes proper validation, error handling, and caching
"""

from flask import Flask, request, jsonify
import os
from typing import Dict, Tuple, List, Optional
import logging
from functools import wraps
import time
from datetime import datetime, timedelta

# Import new services
from tomtom_traffic import TomTomTrafficManager
from yelp_poi import YelpPOIManager
from osmnx_routing import get_route as osmnx_get_route

# Configure logging with timestamps and levels
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# Simple in-memory cache (use Redis in production)
_CACHE = {}
_CACHE_TTL = 300  # 5 minutes

# ============ CACHE DECORATOR ============
def cache_response(ttl_seconds=300):
    """Decorator to cache API responses"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # Create cache key from request data
            cache_key = f"{f.__name__}:{request.get_json() or request.args}"
            
            # Check cache
            if cache_key in _CACHE:
                cached_data, timestamp = _CACHE[cache_key]
                if datetime.now() - timestamp < timedelta(seconds=ttl_seconds):
                    logger.info(f"Cache hit for {f.__name__}")
                    return cached_data
            
            # Execute function
            result = f(*args, **kwargs)
            
            # Store in cache
            _CACHE[cache_key] = (result, datetime.now())
            return result
        return decorated_function
    return decorator

# ============ STARTUP VALIDATION ============
def validate_api_keys():
    """Validate API keys are configured on startup"""
    tomtom_key = os.getenv('TOMTOM_API_KEY')
    yelp_key = os.getenv('YELP_API_KEY')
    
    if not tomtom_key or tomtom_key == 'your-tomtom-key':
        logger.error("TOMTOM_API_KEY not configured")
        raise ValueError("Missing TOMTOM_API_KEY in environment")
    
    if not yelp_key or yelp_key == 'your-yelp-key':
        logger.error("YELP_API_KEY not configured")
        raise ValueError("Missing YELP_API_KEY in environment")
    
    logger.info("API keys validated successfully")
    return True

# Initialize API managers with keys from environment variables
try:
    validate_api_keys()
    TOMTOM_API_KEY = os.getenv('TOMTOM_API_KEY')
    YELP_API_KEY = os.getenv('YELP_API_KEY')
    tomtom_manager = TomTomTrafficManager(TOMTOM_API_KEY)
    yelp_manager = YelpPOIManager(YELP_API_KEY)
except ValueError as e:
    logger.error(f"Startup error: {e}")
    raise

# ============ VALIDATION HELPERS ============
def validate_coordinates(lat: float, lon: float) -> bool:
    """Validate latitude and longitude are valid"""
    return -90 <= lat <= 90 and -180 <= lon <= 180

def validate_route_params(start: List, end: List) -> Tuple[bool, Optional[str]]:
    """Validate route request parameters"""
    if not start or not end:
        return False, "Start and end coordinates required"
    
    if len(start) != 2 or len(end) != 2:
        return False, "Coordinates must be [lat, lon]"
    
    try:
        start_lat, start_lon = float(start[0]), float(start[1])
        end_lat, end_lon = float(end[0]), float(end[1])
    except (ValueError, TypeError):
        return False, "Coordinates must be valid numbers"
    
    if not (validate_coordinates(start_lat, start_lon) and 
            validate_coordinates(end_lat, end_lon)):
        return False, "Coordinates out of valid range"
    
    # Check for minimum distance (avoid routing to same point)
    import math
    distance = math.sqrt((start_lat - end_lat)**2 + (start_lon - end_lon)**2)
    if distance < 0.001:  # ~100 meters
        return False, "Start and end points too close"
    
    return True, None

# ============ HEALTH CHECK ============
@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'ok',
        'tomtom_configured': bool(TOMTOM_API_KEY),
        'yelp_configured': bool(YELP_API_KEY),
        'timestamp': datetime.now().isoformat()
    }), 200

# ============ ENHANCED ROUTE ENDPOINT (FIXED) ============
@app.route('/route', methods=['POST'])
@cache_response(ttl_seconds=300)
def enhanced_route():
    """
    Enhanced route calculation with traffic and POI data
    
    Request body:
    {
        "start": [lat, lon],
        "end": [lat, lon],
        "vehicle_type": "car",
        "optimize_for": "time",
        "include_traffic": true,
        "include_pois": true
    }
    """
    try:
        # Validate request has JSON
        data = request.get_json()
        if not data:
            logger.warning("Request body missing or not JSON")
            return jsonify({"error": "Request body must be JSON"}), 400
        
        # Extract parameters
        start = data.get('start', [])
        end = data.get('end', [])
        
        # VALIDATION: Check coordinates
        is_valid, error_msg = validate_route_params(start, end)
        if not is_valid:
            logger.warning(f"Invalid route parameters: {error_msg}")
            return jsonify({"error": error_msg}), 400
        
        # Extract other parameters with defaults
        vehicle_type = data.get('vehicle_type', 'car')
        optimize_for = data.get('optimize_for', 'time')
        include_traffic = data.get('include_traffic', True)
        include_pois = data.get('include_pois', True)
        
        # Validate vehicle_type
        valid_vehicle_types = ['car', 'truck', 'motorcycle', 'walk']
        if vehicle_type not in valid_vehicle_types:
            logger.warning(f"Invalid vehicle type: {vehicle_type}")
            return jsonify({
                "error": f"vehicle_type must be one of {valid_vehicle_types}"
            }), 400
        
        start_tuple = tuple(start)
        end_tuple = tuple(end)
        
        logger.info(f"Computing route from {start_tuple} to {end_tuple}")
        
        # Get base route
        if include_traffic:
            try:
                route_data = tomtom_manager.get_traffic_aware_route(
                    start_tuple, end_tuple, vehicle_type
                )
            except Exception as e:
                logger.error(f"TomTom API error: {e}")
                return jsonify({
                    "error": "Traffic service unavailable",
                    "detail": str(e)
                }), 503
            
            if not route_data:
                logger.info(f"No route found")
                return jsonify({"error": "No route found"}), 404
            
            waypoints = route_data.get('waypoints', [])
            distance = route_data.get('distance_meters', 0)
            travel_time = route_data.get('time_seconds', 0)
            traffic_delay = route_data.get('traffic_delay_seconds', 0)
            
        else:
            try:
                route_data = osmnx_get_route(
                    start_tuple, end_tuple, vehicle_type, optimize_for
                )
            except Exception as e:
                logger.error(f"OSMnx routing error: {e}")
                return jsonify({
                    "error": "Routing service error",
                    "detail": str(e)
                }), 503
            
            if not route_data:
                logger.info(f"No route found")
                return jsonify({"error": "No route found"}), 404
            
            waypoints = route_data.get('route', [])
            distance = route_data.get('distance', 0)
            travel_time = route_data.get('time', 0)
            traffic_delay = 0
        
        response_data = {
            'route': waypoints,
            'distance_meters': distance,
            'travel_time_seconds': travel_time,
            'traffic_delay_seconds': traffic_delay,
        }
        
        # Add POIs if requested
        if include_pois and waypoints:
            try:
                poi_types = data.get('poi_types', ['gas_stations', 'restaurants'])
                pois = yelp_manager.search_along_route(waypoints, poi_types)
                response_data['pois'] = pois
            except Exception as e:
                logger.warning(f"POI search error: {e}")
                # Don't fail the entire request if POI search fails
                response_data['pois'] = []
        
        logger.info(f"Route calculated: {distance}m in {travel_time}s")
        return jsonify(response_data), 200
        
    except Exception as e:
        logger.error(f"Unexpected error in enhanced_route: {e}", exc_info=True)
        return jsonify({
            "error": "Internal server error",
            "detail": str(e) if app.debug else None
        }), 500


# ============ TRAFFIC ENDPOINTS (FIXED) ============
@app.route('/traffic/incidents', methods=['POST'])
def get_incidents():
    """Get traffic incidents in a bounding box with validation"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({"error": "Request body must be JSON"}), 400
        
        bbox = data.get('bbox', [])
        
        # Validate bbox
        if not bbox or len(bbox) != 4:
            return jsonify({"error": "bbox must be [min_lat, min_lon, max_lat, max_lon]"}), 400
        
        try:
            min_lat, min_lon, max_lat, max_lon = [float(x) for x in bbox]
        except (ValueError, TypeError):
            return jsonify({"error": "bbox coordinates must be valid numbers"}), 400
        
        # Validate coordinate ranges
        if not all(validate_coordinates(lat, lon) 
                   for lat, lon in [(min_lat, min_lon), (max_lat, max_lon)]):
            return jsonify({"error": "Coordinates out of valid range"}), 400
        
        incident_types = data.get('incident_types')
        
        try:
            incidents = tomtom_manager.get_traffic_incidents(
                (min_lat, min_lon, max_lat, max_lon), 
                incident_types
            )
        except Exception as e:
            logger.error(f"Traffic incidents error: {e}")
            return jsonify({
                "error": "Traffic service error",
                "detail": str(e)
            }), 503
        
        return jsonify({
            'incidents': incidents or [],
            'count': len(incidents) if incidents else 0
        }), 200
        
    except Exception as e:
        logger.error(f"Error in get_incidents: {e}", exc_info=True)
        return jsonify({"error": str(e)}), 500


@app.route('/pois/search', methods=['GET'])
def search_pois():
    """Search for POIs near a location with validation"""
    try:
        # Validate required parameters
        lat_str = request.args.get('latitude')
        lon_str = request.args.get('longitude')
        
        if not lat_str or not lon_str:
            return jsonify({
                "error": "Missing required parameters: latitude, longitude"
            }), 400
        
        try:
            lat = float(lat_str)
            lon = float(lon_str)
        except ValueError:
            return jsonify({
                "error": "latitude and longitude must be valid numbers"
            }), 400
        
        # Validate coordinates
        if not validate_coordinates(lat, lon):
            return jsonify({"error": "Coordinates out of valid range"}), 400
        
        poi_type = request.args.get('type', 'restaurants')
        
        try:
            radius = int(request.args.get('radius', 1000))
            limit = int(request.args.get('limit', 10))
        except ValueError:
            return jsonify({
                "error": "radius and limit must be valid integers"
            }), 400
        
        # Validate ranges
        if radius < 100 or radius > 10000:
            return jsonify({"error": "radius must be between 100 and 10000"}), 400
        if limit < 1 or limit > 50:
            return jsonify({"error": "limit must be between 1 and 50"}), 400
        
        try:
            pois = yelp_manager.search_nearby_pois(
                lat, lon, poi_type, radius, limit
            )
        except Exception as e:
            logger.error(f"POI search error: {e}")
            return jsonify({
                "error": "POI search failed",
                "detail": str(e)
            }), 503
        
        return jsonify({
            'pois': pois or [],
            'count': len(pois) if pois else 0
        }), 200
        
    except Exception as e:
        logger.error(f"Error in search_pois: {e}", exc_info=True)
        return jsonify({"error": str(e)}), 500


# ============ ERROR HANDLERS ============
@app.errorhandler(400)
def bad_request(error):
    return jsonify({"error": "Bad request", "detail": str(error)}), 400

@app.errorhandler(404)
def not_found(error):
    return jsonify({"error": "Endpoint not found"}), 404

@app.errorhandler(500)
def internal_error(error):
    logger.error(f"Internal server error: {error}", exc_info=True)
    return jsonify({"error": "Internal server error"}), 500


if __name__ == '__main__':
    logger.info("Starting RFMaps API Server")
    app.run(host='0.0.0.0', port=5000, debug=False)
