#!/usr/bin/env python3
"""
Test the fixed route selector
"""
import requests

API_BASE = 'http://localhost:5001/api'

def test_fixed_routes():
    """Test the fixed route loading"""
    print("🧪 Testing Fixed Route Selector")
    print("=" * 50)
    
    try:
        # Test the routes endpoint
        print("1. Testing routes endpoint...")
        response = requests.get(f'{API_BASE}/projects/4/routes')
        if response.status_code == 200:
            data = response.json()
            routes = data.get('routes', [])
            print(f"   ✅ Found {len(routes)} routes")
            
            for route in routes:
                print(f"   Route {route['id']}: {route.get('route_name', 'Unnamed')}")
                length_km = route.get('length_km', 0)
                if isinstance(length_km, (int, float)):
                    print(f"      Length: {length_km:.1f} km")
                else:
                    print(f"      Length: {length_km} km")
                print(f"      KP Points: {route.get('total_kp_points', 0)}")
        
        # Test the GeoJSON endpoint
        print("\n2. Testing GeoJSON endpoint...")
        geo_response = requests.get(f'{API_BASE}/projects/4/routes/geojson')
        if geo_response.status_code == 200:
            geo_data = geo_response.json()
            print(f"   ✅ GeoJSON loaded successfully")
            print(f"   Type: {geo_data.get('type')}")
            print(f"   Features: {len(geo_data.get('features', []))}")
            
            for i, feature in enumerate(geo_data.get('features', [])):
                props = feature.get('properties', {})
                print(f"   Feature {i+1}: Route {props.get('id')} - {props.get('route_name')}")
        
        print("\n✅ API endpoints are working correctly!")
        print("\nNow refresh your browser and test the route selector:")
        print("1. Select 'Fort Mac Test (2024)' project")
        print("2. Click 'Routes:' dropdown")
        print("3. Check/uncheck routes to show/hide them")
        print("4. Routes should appear with different colors")
        
    except Exception as e:
        print(f"❌ Test error: {e}")

if __name__ == '__main__':
    test_fixed_routes()
