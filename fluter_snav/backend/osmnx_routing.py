import osmnx as ox
import networkx as nx
import folium
import math

# Konfigurasi awal
ox.settings.log_console = True
ox.settings.use_cache = True

def get_route(start_point, end_point, vehicle_type='car', optimize_for='time', options=None):
    """
    Mendapatkan rute berdasarkan jenis kendaraan dan optimisasi
    Parameter:
    - start_point: (lat, lon)
    - end_point: (lat, lon)
    - vehicle_type: 'car', 'motorcycle', 'walk', 'truck'
    - optimize_for: 'time', 'distance', 'fuel_kmpl', 'fuel_kwh'
    - options: dict with optional keys:
        - avoid_highways: bool
        - avoid_tolls: bool
        - avoid_ferries: bool
        - prefer_highways: bool
        - traffic_multiplier: float (global multiplier, default 1.0)
        - departure_time: datetime.datetime (used to infer simple peak-hour multiplier)
        - alternatives: int number of alternative routes to consider (default 1)
    """
    
    # parse options
    opts = options or {}
    avoid_highways = bool(opts.get('avoid_highways'))
    avoid_tolls = bool(opts.get('avoid_tolls'))
    avoid_ferries = bool(opts.get('avoid_ferries'))
    prefer_highways = bool(opts.get('prefer_highways'))
    traffic_multiplier = float(opts.get('traffic_multiplier', 1.0))
    departure_time = opts.get('departure_time')
    alternatives = int(opts.get('alternatives', 1))

    # simple departure_time -> peak multiplier heuristic if provided
    if departure_time is not None:
        try:
            hour = departure_time.hour
            # Morning/evening peaks raise travel time by 20-40%
            if 7 <= hour <= 9 or 16 <= hour <= 19:
                traffic_multiplier = max(traffic_multiplier, 1.3)
            elif 6 <= hour < 7 or 9 < hour < 16:
                traffic_multiplier = max(traffic_multiplier, 1.1)
        except Exception:
            pass

    # Dapatkan network graph berdasarkan jenis kendaraan
    if vehicle_type == 'car':
        G = ox.graph_from_point(start_point, dist=5000, network_type='drive')
        G = ox.add_edge_speeds(G)
        G = ox.add_edge_travel_times(G)
    elif vehicle_type == 'motorcycle':
        G = ox.graph_from_point(start_point, dist=5000, network_type='drive')
        # Motor bisa melalui jalan yang lebih kecil
        G = ox.add_edge_speeds(G)
        G = ox.add_edge_travel_times(G)
    elif vehicle_type == 'walk':
        G = ox.graph_from_point(start_point, dist=3000, network_type='walk')
        # ensure travel_time exists for walking edges (estimate using 5 km/h)
        walk_speed_kph = 5.0
        for u, v, k, data in G.edges(keys=True, data=True):
            length_km = data.get('length', 0) / 1000.0
            data.setdefault('speed_kph', walk_speed_kph)
            data['travel_time'] = (length_km / data['speed_kph']) * 3600.0
    elif vehicle_type == 'truck':
        G = ox.graph_from_point(start_point, dist=10000, network_type='drive')
        # Truk tidak bisa melalui jalan kecil/tertentu
        G = ox.utils_graph.remove_edges(G, ox.utils_graph.get_edges_by_attributes(G, {'highway': ['residential', 'unclassified']}))
        G = ox.add_edge_speeds(G)
        G = ox.add_edge_travel_times(G)
    
    # Tambahkan atribut khusus untuk optimisasi bahan bakar
    G = add_fuel_consumption_attributes(G, vehicle_type)

    # Apply traffic multiplier to travel_time if necessary (simple model)
    if traffic_multiplier != 1.0:
        for u, v, k, data in G.edges(keys=True, data=True):
            if 'travel_time' in data and data['travel_time'] is not None:
                data['travel_time'] = float(data['travel_time']) * traffic_multiplier

    # Apply avoid/prefer rules by removing or reweighting edges
    edges_to_remove = []
    for u, v, k, data in G.edges(keys=True, data=True):
        highway = data.get('highway')
        if isinstance(highway, list):
            highway_val = highway[0]
        else:
            highway_val = highway

        # avoid highways
        if avoid_highways and highway_val in ['motorway', 'motorway_link', 'trunk', 'trunk_link']:
            edges_to_remove.append((u, v, k))

        # avoid tolls (if toll tag exists)
        if avoid_tolls and (data.get('toll') in [True, 'yes', '1', 'true'] or data.get('toll') == 'yes'):
            edges_to_remove.append((u, v, k))

        # avoid ferries
        if avoid_ferries and (data.get('route') == 'ferry' or data.get('ferry') in [True, 'yes']):
            edges_to_remove.append((u, v, k))

        # prefer highways: decrease effective travel_time for highways to bias route
        if prefer_highways and highway_val in ['motorway', 'motorway_link', 'trunk', 'trunk_link']:
            if 'travel_time' in data and data['travel_time'] is not None:
                # scale down travel_time slightly to prefer highways
                data['travel_time'] = float(data['travel_time']) * 0.9

    if edges_to_remove:
        G.remove_edges_from(edges_to_remove)
    
    # Temukan node terdekat
    orig_node = ox.distance.nearest_nodes(G, start_point[1], start_point[0])
    dest_node = ox.distance.nearest_nodes(G, end_point[1], end_point[0])
    
    # Tentukan weight berdasarkan optimisasi
    if optimize_for == 'time':
        weight = 'travel_time'
    elif optimize_for == 'distance':
        weight = 'length'
    elif optimize_for == 'fuel_kmpl':
        weight = 'fuel_consumption_kmpl'
    elif optimize_for == 'fuel_kwh':
        weight = 'fuel_consumption_kwh'
    
    # Compute one or more shortest simple paths (alternatives)
    try:
        if alternatives is None or alternatives <= 1:
            route = nx.shortest_path(G, orig_node, dest_node, weight=weight)
            return G, route
        else:
            # return first viable route among k alternatives
            k = max(1, alternatives)
            paths_gen = nx.shortest_simple_paths(G, orig_node, dest_node, weight=weight)
            first = None
            for idx, p in enumerate(paths_gen):
                if idx == 0:
                    first = p
                if idx >= k - 1:
                    break
            return G, first
    except nx.NetworkXNoPath:
        print("Tidak ada rute yang ditemukan")
        return None, None

def add_fuel_consumption_attributes(G, vehicle_type):
    """
    Menambahkan atribut konsumsi bahan bakar ke edges graph
    """
    # Asumsi konsumsi bahan bakar berdasarkan jenis kendaraan (dalam km/l atau km/kWh)
    fuel_params = {
        'car': {'urban': 10, 'highway': 15, 'default': 12},
        'motorcycle': {'urban': 25, 'highway': 35, 'default': 30},
        'truck': {'urban': 5, 'highway': 8, 'default': 6}
    }
    
    for u, v, k, data in G.edges(keys=True, data=True):
        # Tentukan kecepatan berdasarkan jenis jalan
        highway_type = data.get('highway', '')
        if isinstance(highway_type, list):
            highway_type = highway_type[0]
        
        # Klasifikasi jenis jalan
        if highway_type in ['motorway', 'motorway_link', 'trunk', 'trunk_link']:
            road_type = 'highway'
        elif highway_type in ['residential', 'service', 'unclassified', 'living_street']:
            road_type = 'urban'
        else:
            road_type = 'default'
        
        # Hitung konsumsi bahan bakar
        if vehicle_type in fuel_params:
            kmpl = fuel_params[vehicle_type].get(road_type, fuel_params[vehicle_type]['default'])
            data['fuel_consumption_kmpl'] = data['length']/1000 / kmpl  # liter
            
            # Untuk EV: asumsi 0.2 kWh/km untuk mobil listrik
            if vehicle_type == 'car':
                data['fuel_consumption_kwh'] = data['length']/1000 * 0.2  # kWh
        else:
            # Default untuk pejalan kaki atau lainnya
            data['fuel_consumption_kmpl'] = 0
            data['fuel_consumption_kwh'] = 0
    
    return G

def plot_route(G, route, vehicle_type):
    """Visualisasi rute dengan Folium"""
    if not route:
        print("Tidak ada rute untuk diplot")
        return
    
    # Hitung statistik rute
    route_length = sum(ox.utils_graph.get_route_edge_attributes(G, route, 'length'))/1000  # km
    route_time = sum(ox.utils_graph.get_route_edge_attributes(G, route, 'travel_time'))/60  # menit

    # helper conversions
    def l_per_100km(total_liters, km):
        return (total_liters / km * 100) if km > 0 else 0.0

    def kwh_per_100km(total_kwh, km):
        return (total_kwh / km * 100) if km > 0 else 0.0

    def mpg_from_liters(total_liters, km, gallons='us'):
        # gallons: 'us' or 'imp'
        if total_liters <= 0:
            return 0.0
        liters_per_gallon = 3.785411784 if gallons == 'us' else 4.54609
        miles = km * 0.621371
        gallons_used = total_liters / liters_per_gallon
        return miles / gallons_used if gallons_used > 0 else 0.0

    def miles_per_kwh(total_kwh, km):
        miles = km * 0.621371
        return miles / total_kwh if total_kwh > 0 else 0.0

    if vehicle_type in ['car', 'motorcycle', 'truck']:
        # note: in add_fuel_consumption_attributes we stored per-edge consumed liters in
        # the key 'fuel_consumption_kmpl' (which represents liters consumed for that edge)
        total_liters = sum(ox.utils_graph.get_route_edge_attributes(G, route, 'fuel_consumption_kmpl'))
        total_kwh = sum(ox.utils_graph.get_route_edge_attributes(G, route, 'fuel_consumption_kwh') or [])

        l100 = l_per_100km(total_liters, route_length)
        kwh100 = kwh_per_100km(total_kwh, route_length)
        mpg_us = mpg_from_liters(total_liters, route_length, gallons='us')
        mpg_imp = mpg_from_liters(total_liters, route_length, gallons='imp')
        mp_kwh = miles_per_kwh(total_kwh, route_length)

        stats = (
            f"Panjang: {route_length:.1f} km | Waktu: {route_time:.1f} menit | "
            f"BBM: {total_liters:.2f} L ({l100:.2f} L/100km) | "
            f"EV: {total_kwh:.2f} kWh ({kwh100:.2f} kWh/100km) | "
            f"MPG(US): {mpg_us:.1f} | MPG(Imp): {mpg_imp:.1f} | Miles/kWh: {mp_kwh:.2f}"
        )
    else:
        stats = f"Panjang: {route_length:.1f} km | Waktu: {route_time:.1f} menit"
    
    # Buat peta
    m = ox.plot_route_folium(G, route, popup_attribute=stats)
    
    # Tambahkan marker start dan end
    start_point = (G.nodes[route[0]]['y'], G.nodes[route[0]]['x'])
    end_point = (G.nodes[route[-1]]['y'], G.nodes[route[-1]]['x'])
    
    folium.Marker(
        location=start_point,
        icon=folium.Icon(color='green', icon='play', prefix='fa')
    ).add_to(m)
    
    folium.Marker(
        location=end_point,
        icon=folium.Icon(color='red', icon='stop', prefix='fa')
    ).add_to(m)
    
    return m

# Contoh penggunaan
if __name__ == "__main__":
    # Koordinat contoh (Jakarta)
    start_point = (-6.200000, 106.816666)  # Monas
    end_point = (-6.175392, 106.827153)    # Istana Merdeka
    
    # Dapatkan rute untuk mobil dengan optimisasi bahan bakar
    G, route = get_route(start_point, end_point, vehicle_type='car', optimize_for='fuel_kmpl')
    if route:
        m = plot_route(G, route, 'car')
        m.save('car_route_fuel.html')
    
    # Dapatkan rute untuk motor
    G, route = get_route(start_point, end_point, vehicle_type='motorcycle', optimize_for='time')
    if route:
        m = plot_route(G, route, 'motorcycle')
        m.save('motorcycle_route.html')
    
    # Dapatkan rute untuk pejalan kaki
    G, route = get_route(start_point, end_point, vehicle_type='walk', optimize_for='distance')
    if route:
        m = plot_route(G, route, 'walk')
        m.save('walking_route.html')
    
    # Dapatkan rute untuk truk
    G, route = get_route(start_point, end_point, vehicle_type='truck', optimize_for='fuel_kmpl')
    if route:
        m = plot_route(G, route, 'truck')
        m.save('truck_route.html')