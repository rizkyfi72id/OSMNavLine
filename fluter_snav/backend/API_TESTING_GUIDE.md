# API Testing Guide

## Prerequisites

- `curl` or Postman installed
- Backend running on `http://localhost:5000`
- Valid TomTom and Yelp API keys configured

---

## 1. Health Check

```bash
curl http://localhost:5000/health
```

**Expected Response:**
```json
{
  "status": "ok",
  "tomtom_configured": true,
  "yelp_configured": true
}
```

---

## 2. Traffic Endpoints

### Get Real-Time Traffic Flow

```bash
curl "http://localhost:5000/traffic/flow?latitude=21.028&longitude=105.853&radius=1000"
```

**Response:**
```json
{
  "flowSegmentData": {
    "currentSpeed": 45,
    "freeFlowSpeed": 70,
    "currentTravelTime": 120,
    "freeFlowTravelTime": 85,
    "confidence": 0.85
  }
}
```

### Get Traffic Incidents

```bash
curl -X POST http://localhost:5000/traffic/incidents \
  -H "Content-Type: application/json" \
  -d '{
    "bbox": [20.9, 105.7, 21.1, 105.9],
    "incident_types": ["ACCIDENT", "CONGESTION"]
  }'
```

**Response:**
```json
{
  "incidents": [
    {
      "id": "123",
      "type": "ACCIDENT",
      "location": [21.0, 105.8],
      "severity": "MAJOR",
      "description": "Multi-vehicle accident"
    }
  ],
  "count": 1
}
```

---

## 3. POI Endpoints

### Search Restaurants

```bash
curl "http://localhost:5000/pois/search?latitude=21.028&longitude=105.853&type=restaurants&radius=1000&limit=5"
```

**Response:**
```json
{
  "pois": [
    {
      "id": "yelp-1",
      "name": "Pizza House",
      "latitude": 21.030,
      "longitude": 105.855,
      "distance_meters": 250,
      "rating": 4.5,
      "review_count": 120,
      "is_open": true,
      "phone": "+84 123 456 789",
      "address": "123 Main Street"
    }
  ],
  "count": 1
}
```

### Search Gas Stations

```bash
curl "http://localhost:5000/pois/search?latitude=21.028&longitude=105.853&type=gas_stations&radius=1000"
```

### Search Hotels

```bash
curl "http://localhost:5000/pois/search?latitude=21.028&longitude=105.853&type=hotels&radius=2000"
```

---

## 4. Route Endpoints

### Get Simple Route (No Traffic/POIs)

```bash
curl -X POST http://localhost:5000/route \
  -H "Content-Type: application/json" \
  -d '{
    "start": [21.0285, 105.8537],
    "end": [21.0355, 105.8465],
    "include_traffic": false,
    "include_pois": false
  }'
```

### Get Route with Traffic Only

```bash
curl -X POST http://localhost:5000/route \
  -H "Content-Type: application/json" \
  -d '{
    "start": [21.0285, 105.8537],
    "end": [21.0355, 105.8465],
    "include_traffic": true,
    "include_pois": false
  }'
```

### Get Full Route (Traffic + POIs)

```bash
curl -X POST http://localhost:5000/route \
  -H "Content-Type: application/json" \
  -d '{
    "start": [21.0285, 105.8537],
    "end": [21.0355, 105.8465],
    "vehicle_type": "car",
    "include_traffic": true,
    "include_pois": true,
    "poi_types": ["gas_stations", "restaurants", "rest_areas"],
    "vehicle_weight": 3500,
    "vehicle_length": 6.0,
    "vehicle_fuel_efficiency": 12.0
  }'
```

**Response:**
```json
{
  "route": [[21.028, 105.853], [21.030, 105.855], ...],
  "distance_meters": 5000,
  "travel_time_seconds": 300,
  "traffic_delay_seconds": 45,
  "estimated_fuel": 0.42,
  "traffic_analysis": {
    "congestion_level": "light",
    "total_delay_seconds": 30,
    "segments": [...]
  },
  "pois": {
    "gas_stations": [{...}],
    "restaurants": [{...}],
    "rest_areas": [{...}]
  },
  "recommended_gas_stations": [{...}],
  "break_point_restaurants": [{...}]
}
```

---

## 5. Gas Stations Finder

```bash
curl -X POST http://localhost:5000/pois/gas-stations \
  -H "Content-Type: application/json" \
  -d '{
    "waypoints": [
      [21.0285, 105.8537],
      [21.0355, 105.8465],
      [21.0420, 105.8500]
    ],
    "fuel_range_km": 500
  }'
```

---

## 6. Restaurants Finder

```bash
curl -X POST http://localhost:5000/pois/restaurants \
  -H "Content-Type: application/json" \
  -d '{
    "waypoints": [
      [21.0285, 105.8537],
      [21.0355, 105.8465],
      [21.0420, 105.8500]
    ]
  }'
```

---

## 7. Route Comparison

```bash
curl -X POST http://localhost:5000/route/compare \
  -H "Content-Type: application/json" \
  -d '{
    "routes": [
      {
        "waypoints": [
          [21.0285, 105.8537],
          [21.0355, 105.8465]
        ]
      },
      {
        "waypoints": [
          [21.0285, 105.8537],
          [21.0320, 105.8470],
          [21.0355, 105.8465]
        ]
      }
    ]
  }'
```

**Response:**
```json
{
  "comparisons": [
    {
      "route_index": 0,
      "congestion_level": "light",
      "total_delay_seconds": 30
    },
    {
      "route_index": 1,
      "congestion_level": "moderate",
      "total_delay_seconds": 60
    }
  ],
  "recommended_route": {
    "route_index": 0,
    "congestion_level": "light"
  }
}
```

---

## 8. Business Details

```bash
curl "http://localhost:5000/pois/business/yelp-123"
```

**Response:**
```json
{
  "id": "yelp-123",
  "name": "Pizza House",
  "rating": 4.5,
  "phone": "+84 123 456 789",
  "website": "https://pizzahouse.com",
  "hours": {...},
  "address": ["123 Main St", "City, Country"],
  "photos": ["url1", "url2"],
  "reviews": [...]
}
```

---

## Testing with Postman

### 1. Import Collection

Create a new Postman collection with these requests:

- **GET** `http://localhost:5000/health`
- **GET** `http://localhost:5000/traffic/flow` (with query params)
- **POST** `http://localhost:5000/traffic/incidents`
- **GET** `http://localhost:5000/pois/search` (with query params)
- **POST** `http://localhost:5000/route`
- **POST** `http://localhost:5000/pois/route`
- **POST** `http://localhost:5000/pois/gas-stations`
- **POST** `http://localhost:5000/route/compare`

### 2. Set Environment Variables

```
baseUrl: http://localhost:5000
lat1: 21.0285
lon1: 105.8537
lat2: 21.0355
lon2: 105.8465
```

### 3. Use in Requests

```
GET {{baseUrl}}/traffic/flow?latitude={{lat1}}&longitude={{lon1}}
POST {{baseUrl}}/route
```

---

## Expected Responses by Endpoint

| Endpoint | Status | Data |
|----------|--------|------|
| `/health` | 200 | Config info |
| `/traffic/flow` | 200 | Traffic data |
| `/traffic/incidents` | 200 | Incident list |
| `/pois/search` | 200 | POI list |
| `/pois/business/<id>` | 200/404 | Business details |
| `/route` | 200/404 | Route data |
| `/pois/route` | 200 | POI map |
| `/pois/gas-stations` | 200 | Gas stations |
| `/pois/restaurants` | 200 | Restaurants |
| `/route/compare` | 200 | Comparison |

---

## Error Handling

### Invalid API Key
```json
{
  "error": "Unauthorized. Check API keys in .env"
}
```

### Missing Parameters
```json
{
  "error": "Missing required parameter: start"
}
```

### No Results
```json
{
  "route": [],
  "error": "No route found"
}
```

### Rate Limited
```json
{
  "error": "Rate limit exceeded. Please retry later."
}
```

---

## Performance Testing

### Single Route Request
```bash
time curl -X POST http://localhost:5000/route \
  -H "Content-Type: application/json" \
  -d '{...}'
```

**Expected time: 1.5-2s (first call), 200-500ms (cached)**

### Multiple POI Searches
```bash
for i in {1..10}; do
  curl "http://localhost:5000/pois/search?latitude=21.028&longitude=105.853&type=restaurants" &
done
wait
```

**Expected: All complete in <5s**

---

## Caching Verification

### Call 1 (Cache miss)
```bash
time curl "http://localhost:5000/traffic/flow?latitude=21.028&longitude=105.853"
# Result: 800-1200ms
```

### Call 2 (Cache hit) - within 60s
```bash
time curl "http://localhost:5000/traffic/flow?latitude=21.028&longitude=105.853"
# Result: <100ms
```

### Call 3 (Cache expired) - after 60s
```bash
sleep 61
time curl "http://localhost:5000/traffic/flow?latitude=21.028&longitude=105.853"
# Result: 800-1200ms
```

---

## Debugging

### Check Backend Logs
```
Flask debug output shows all requests/responses
Look for errors or warnings
```

### Verify API Keys
```bash
# In Python
import os
print(os.getenv('TOMTOM_API_KEY'))
print(os.getenv('YELP_API_KEY'))
```

### Test API Keys Directly

**TomTom:**
```bash
curl "https://api.tomtom.com/traffic/services/4/flowSegmentData/json?key=YOUR_KEY&point=21.028,105.853"
```

**Yelp:**
```bash
curl -H "Authorization: Bearer YOUR_KEY" \
  "https://api.yelp.com/v3/businesses/search?latitude=21.028&longitude=105.853&categories=restaurants"
```

---

## Common Issues

### "Connection refused"
- Check backend is running: `python api_enhanced.py`
- Check port 5000 is available: `lsof -i :5000`

### "401 Unauthorized"
- Check API keys in `.env`
- Verify keys are correct
- Make sure keys are active in their dashboards

### "Empty results"
- Check coordinates are valid
- Verify location has POIs/data
- Check region is supported

### "Timeout"
- Increase request timeout (30s+)
- Check internet connection
- Check API endpoints are up

---

## Next Steps

After testing:
1. ✅ All endpoints working
2. ✅ Data looks correct
3. ✅ Performance acceptable
4. ✅ Errors handled gracefully

Then:
- Deploy backend to server
- Update Flutter baseUrl
- Implement UI components
- Test on actual device

Good luck! 🚀
