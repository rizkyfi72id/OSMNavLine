from flask import Flask, request, jsonify
import networkx as nx
from routing import compute_fuel_costs, find_route

app = Flask(__name__)

# Example: Load or build your graph here (replace with your actual graph)
graph = nx.Graph()
# ... add nodes and edges to graph ...

@app.route('/route', methods=['POST'])
def route():
    data = request.get_json()
    start = data.get('start')
    end = data.get('end')
    vehicle_weight = data.get('vehicle_weight', 3500)
    vehicle_length = data.get('vehicle_length', 6.0)
    vehicle_fuel_efficiency = data.get('vehicle_fuel_efficiency', 12.0)

    # Compute fuel costs for this vehicle
    compute_fuel_costs(graph, vehicle_weight, vehicle_length, vehicle_fuel_efficiency)
    route, total_fuel = find_route(graph, start, end)
    if route:
        return jsonify({
            "route": route,
            "estimated_fuel": total_fuel
        })
    else:
        return jsonify({"error": "No route found"}), 404

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)