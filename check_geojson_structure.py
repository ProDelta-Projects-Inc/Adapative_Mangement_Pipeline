#!/usr/bin/env python3
"""
Check the GeoJSON structure from the API
"""
import requests
import json

API_BASE = 'http://localhost:5001/api'

def check_geojson_structure():
    """Check what the GeoJSON endpoint returns"""
    print("🔍 Checking GeoJSON Structure")
    print("=" * 50)
    
    try:
        # Get the GeoJSON data
        response = requests.get(f'{API_BASE}/projects/4/routes/geojson')
        print(f"Status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print(f"Response keys: {list(data.keys())}")
            
            if 'geojson' in data:
                geojson = data['geojson']
                print(f"GeoJSON type: {geojson.get('type')}")
                
                if 'features' in geojson:
                    features = geojson['features']
                    print(f"Number of features: {len(features)}")
                    
                    for i, feature in enumerate(features):
                        print(f"\nFeature {i+1}:")
                        print(f"  Type: {feature.get('type')}")
                        print(f"  Geometry type: {feature.get('geometry', {}).get('type')}")
                        
                        properties = feature.get('properties', {})
                        print(f"  Properties: {list(properties.keys())}")
                        
                        # Look for route ID in properties
                        if 'route_id' in properties:
                            print(f"  Route ID: {properties['route_id']}")
                        elif 'id' in properties:
                            print(f"  ID: {properties['id']}")
                        
                        # Show first few coordinates
                        coords = feature.get('geometry', {}).get('coordinates', [])
                        if coords:
                            print(f"  Coordinates (first 2): {coords[:2]}")
            else:
                print("No 'geojson' key in response")
                print(f"Full response: {json.dumps(data, indent=2)}")
        else:
            print(f"Error: {response.text}")
            
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == '__main__':
    check_geojson_structure()
