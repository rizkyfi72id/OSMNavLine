# Quick Start: TomTom Traffic + Yelp POI Integration

## 🚀 Quick Implementation (5 Steps)

### Step 1: Get API Keys (5 minutes)
```
TomTom:  https://developer.tomtom.com → Sign up → Create app → Copy API key
Yelp:    https://www.yelp.com/developers/v3/manage_app → Create app → Copy key
```

### Step 2: Set Up Environment
```bash
cd backend/
pip install -r requirements.txt

# Create .env file
echo "TOMTOM_API_KEY=your-key" > .env
echo "YELP_API_KEY=your-key" >> .env
```

### Step 3: Deploy New Backend
```bash
# Replace old API with enhanced version
cp api_enhanced.py api.py

# Start server
python api.py
# Now running on http://localhost:5000
```

### Step 4: Test Endpoints
```bash
# Test health
curl http://localhost:5000/health

# Test route with traffic
curl -X POST http://localhost:5000/route \
  -H "Content-Type: application/json" \
  -d '{
    "start": [21.0285, 105.8537],
    "end": [21.0355, 105.8465],
    "include_traffic": true,
    "include_pois": true
  }'

# Test search POIs
curl "http://localhost:5000/pois/search?latitude=21.028&longitude=105.853&type=restaurants"
```

### Step 5: Update Flutter Frontend
```dart
// In lib/core/api/api_client.dart

class NavigationService {
  Future<RouteData> getRoute(LatLng start, LatLng end) {
    // Now returns: route + traffic data + POIs
    return apiClient.post('/route', {
      'start': [start.latitude, start.longitude],
      'end': [end.latitude, end.longitude],
      'include_traffic': true,
      'include_pois': true,
    });
  }
}
```

---

## 📊 Feature Matrix

| Feature | TomTom | Yelp | Status |
|---------|--------|------|--------|
| Real-time Traffic | ✅ | - | Ready |
| Traffic Incidents | ✅ | - | Ready |
| Route Optimization | ✅ | - | Ready |
| Gas Station Search | - | ✅ | Ready |
| Restaurant Search | - | ✅ | Ready |
| Business Details | - | ✅ | Ready |
| Ratings/Reviews | - | ✅ | Ready |
| Business Hours | - | ✅ | Ready |
| Phone/Website | - | ✅ | Ready |

---

## 🎯 Common Implementations

### 1. Traffic-Aware Route
```python
# backend/api_enhanced.py
route = tomtom_manager.get_traffic_aware_route(start, end)
# Returns: route with ETA, delays, congestion level
```

### 2. Gas Station Finder
```python
stations = yelp_manager.find_gas_stations_on_route(waypoints, fuel_range)
# Returns: list of nearby gas stations with ratings
```

### 3. Long Trip Break Suggestions
```python
if travel_time > 2 hours:
    restaurants = yelp_manager.find_restaurants_near_route(waypoints)
    # Suggest restaurants for breaks
```

### 4. Route Comparison
```python
comparison = tomtom_manager.analyze_route_for_traffic(route1)
comparison2 = tomtom_manager.analyze_route_for_traffic(route2)
# Compare by congestion level, delay time
```

---

## 📱 UI Integration Examples

### Show Traffic on Map
```dart
// Overlay routes with color coding
if (trafficData.congestionLevel == 'heavy') {
  drawPolylineInRed(route);  // Heavy traffic = red
} else if (trafficData.congestionLevel == 'moderate') {
  drawPolylineInYellow(route);  // Moderate = yellow
} else {
  drawPolylineInGreen(route);  // Clear = green
}
```

### Display Gas Station Markers
```dart
for (var station in gasStations) {
  addMarker(
    position: LatLng(station['latitude'], station['longitude']),
    icon: 'gas_pump_icon',
    infoWindow: InfoWindow(
      title: station['name'],
      snippet: '${station["distance_meters"]}m away'
    )
  );
}
```

### Show POI Info Sheet
```dart
showModalBottomSheet(
  context: context,
  builder: (context) => POIDetailSheet(
    name: poi['name'],
    rating: poi['rating'],
    phone: poi['phone'],
    website: poi['url'],
    hours: poi['hours'],
    photo: poi['image_url'],
  )
);
```

---

## 🔍 Performance Optimization

### Caching Strategy
```python
# TomTom traffic cache: 60 seconds
# Yelp POI cache: 5 minutes

# Reduces API calls by 80-90%
```

### Sampling Strategy
```python
# For long routes, sample waypoints
# 100 waypoints → 10 samples
# 100 x POI types = 1,000 API calls → 10 x 5 = 50 API calls
```

### Batch Processing
```python
# Group nearby POI searches
# Multiple requests merged into single API call
```

---

## 💡 Tips & Best Practices

1. **Always cache** traffic and POI data (60-300 seconds)
2. **Sample waypoints** for long routes to reduce API calls
3. **Filter results** by rating (>4.0 stars recommended)
4. **Handle errors gracefully** - API timeouts happen
5. **Rate limit** - respect free tier limits
6. **Test offline mode** - app should work without APIs

---

## 🐛 Debugging

### Check Configuration
```bash
curl http://localhost:5000/health
# Should show: tomtom_configured: true, yelp_configured: true
```

### View Logs
```bash
# Flask debug mode shows all API calls
# Watch for 401 (auth) and 429 (rate limit) errors
```

### Test Individual Services
```bash
# Test TomTom
curl "http://localhost:5000/traffic/flow?latitude=21.028&longitude=105.853"

# Test Yelp
curl "http://localhost:5000/pois/search?latitude=21.028&longitude=105.853&type=restaurants"
```

---

## 📈 Scalability

### For Production
1. Use **API Gateway** (AWS API Gateway, Kong)
2. Add **Rate Limiting** (Flask-Limiter)
3. Use **Redis Cache** for distributed caching
4. Deploy with **Gunicorn** + **Nginx**
5. Monitor with **Datadog/New Relic**

### Architecture
```
Client Apps
    ↓
API Gateway (rate limiting)
    ↓
Load Balancer
    ↓
Flask Instances (multiple)
    ↓
Redis Cache
    ↓
TomTom API
Yelp API
```

---

## 📚 File Reference

| File | Purpose |
|------|---------|
| `tomtom_traffic.py` | TomTom traffic integration |
| `yelp_poi.py` | Yelp POI search integration |
| `api_enhanced.py` | Flask API with new endpoints |
| `requirements.txt` | Python dependencies |
| `TOMTOM_YELP_INTEGRATION.md` | Detailed documentation |
| `.env` | API keys (create manually) |

---

## ✅ Checklist

- [ ] Get TomTom API key
- [ ] Get Yelp API key
- [ ] Create `.env` file with keys
- [ ] Install dependencies: `pip install -r requirements.txt`
- [ ] Start server: `python api.py`
- [ ] Test endpoints with curl/Postman
- [ ] Update Flutter UI to use new endpoints
- [ ] Test on device
- [ ] Deploy to production
- [ ] Monitor API usage and costs

---

## 🆘 Support

**Error: "401 Unauthorized"**
→ Check API keys in `.env`

**Error: "429 Too Many Requests"**
→ Implement rate limiting, increase cache duration

**Error: "No results"**
→ Check location coordinates, verify API has service in region

**Error: "Timeout"**
→ Add retry logic, increase timeout values

---

## 🎉 Next Features to Add

1. **Incident Alerts** - Notify user of accidents ahead
2. **ETA Updates** - Real-time recalculation based on traffic
3. **Alternative Routes** - Show multiple options with traffic comparison
4. **Bookmarks** - Save favorite POIs
5. **Offline Cache** - Download POI data for offline access
6. **Social Features** - Share routes, traffic reports
7. **Predictive Routing** - ML-based traffic prediction

---

Last Updated: December 2025
