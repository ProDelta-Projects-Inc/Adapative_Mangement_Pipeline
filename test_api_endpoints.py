#!/usr/bin/env python3
"""
Test API endpoints to find the correct structure
"""
import requests

API_BASE = 'http://localhost:5001/api'

def test_api_endpoints():
    """Test different API endpoint patterns"""
    print("🔍 Testing API Endpoints")
    print("=" * 50)
    
    try:
        # Test project 4 routes
        print("1. Testing /projects/4/routes")
        response = requests.get(f'{API_BASE}/projects/4/routes')
        print(f"   Status: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"   Routes found: {len(data.get('routes', []))}")
            
            if data.get('routes'):
                route = data['routes'][0]
                route_id = route['id']
                print(f"   First route ID: {route_id}")
                
                # Test different GeoJSON endpoint patterns
                endpoints_to_test = [
                    f'/projects/4/routes/{route_id}/geojson',
                    f'/projects/4/routes/geojson',
                    f'/routes/{route_id}/geojson',
                    f'/projects/4/geojson',
                ]
                
                print("\n2. Testing GeoJSON endpoints:")
                for endpoint in endpoints_to_test:
                    try:
                        geo_response = requests.get(f'{API_BASE}{endpoint}')
                        print(f"   {endpoint}: {geo_response.status_code}")
                        if geo_response.status_code == 200:
                            geo_data = geo_response.json()
                            print(f"      ✅ SUCCESS - Has geojson: {'geojson' in geo_data}")
                    except Exception as e:
                        print(f"   {endpoint}: ERROR - {e}")
        else:
            print(f"   ERROR: {response.text}")
            
    except Exception as e:
        print(f"❌ Test error: {e}")

def check_api_structure():
    """Check the API structure"""
    print("\n3. Checking API structure:")
    
    try:
        # Check if there's a health endpoint
        response = requests.get(f'{API_BASE}/health')
        print(f"   /health: {response.status_code}")
        
        # Check projects endpoint
        response = requests.get(f'{API_BASE}/projects')
        print(f"   /projects: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print(f"   Projects found: {len(data.get('projects', []))}")
            
    except Exception as e:
        print(f"   Error: {e}")

if __name__ == '__main__':
    test_api_endpoints()
    check_api_structure()
    
    print("\n💡 SOLUTION:")
    print("Based on the test results, I'll update the frontend to use the correct API endpoint structure.")
