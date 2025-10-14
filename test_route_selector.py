#!/usr/bin/env python3
"""
Test the new route selector functionality
"""
import requests

API_BASE = 'http://localhost:5001/api'

def test_route_selector():
    """Test the route selector functionality"""
    print("🧪 Testing Route Selector Functionality")
    print("=" * 50)
    
    try:
        # Test getting projects
        response = requests.get(f'{API_BASE}/projects')
        if response.status_code == 200:
            projects = response.json()['projects']
            print(f"✅ Found {len(projects)} projects")
            
            if projects:
                project_id = projects[0]['id']
                project_name = projects[0]['project_name']
                print(f"   Testing with: {project_name} (ID: {project_id})")
                
                # Test getting routes for project
                routes_response = requests.get(f'{API_BASE}/projects/{project_id}/routes')
                if routes_response.status_code == 200:
                    routes_data = routes_response.json()
                    routes = routes_data.get('routes', [])
                    print(f"✅ Found {len(routes)} routes for project")
                    
                    for i, route in enumerate(routes):
                        print(f"   Route {i+1}: {route.get('route_name', f'Route {route.get('id')}')} - {route.get('length_km', 0):.1f}km")
                        
                        # Test getting individual route GeoJSON
                        geo_response = requests.get(f'{API_BASE}/projects/{project_id}/routes/{route["id"]}/geojson')
                        if geo_response.status_code == 200:
                            print(f"      ✅ GeoJSON available")
                        else:
                            print(f"      ❌ GeoJSON failed: {geo_response.status_code}")
                else:
                    print(f"❌ Routes request failed: {routes_response.status_code}")
        else:
            print(f"❌ Projects request failed: {response.status_code}")
            
    except Exception as e:
        print(f"❌ Test error: {e}")

def show_usage_instructions():
    """Show how to use the new route selector"""
    print("\n🎯 ROUTE SELECTOR USAGE")
    print("=" * 50)
    print("1. 🌐 Open Pipeline_Analysis_R1.html in your browser")
    print("2. 📋 Select a project from the dropdown (top navigation)")
    print("3. 📍 Click the 'Routes:' dropdown in the analysis header")
    print("4. ✅ Check/uncheck routes to show/hide them on the map")
    print("5. 🎨 Each route gets a unique color (blue, green, red, yellow, purple, cyan)")
    print("6. 🔄 Selected routes will be visible on the map")
    print("7. 📊 Run analysis on selected routes")
    
    print("\n🎨 FEATURES:")
    print("• Multi-select dropdown with checkboxes")
    print("• Route info: name, length, KP points, status")
    print("• Color-coded route indicators")
    print("• Real-time map visibility toggle")
    print("• Selected route counter in dropdown button")
    print("• Routes hidden by default - user selects what to see")

if __name__ == '__main__':
    test_route_selector()
    show_usage_instructions()
    
    print("\n🎉 Route Selector System Ready!")
    print("The dropdown allows users to:")
    print("- Select multiple routes for comparison")
    print("- Toggle route visibility individually") 
    print("- See route statistics and status")
    print("- Analyze selected routes together")
