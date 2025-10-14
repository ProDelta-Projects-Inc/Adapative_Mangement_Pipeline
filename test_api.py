#!/usr/bin/env python3
"""
Test API endpoints
"""
import requests
import json

API_BASE = 'http://localhost:5001/api'

def test_health():
    """Test health endpoint"""
    try:
        response = requests.get(f'{API_BASE}/health')
        print(f"✅ Health check: {response.status_code} - {response.json()}")
        return True
    except Exception as e:
        print(f"❌ Health check failed: {e}")
        return False

def test_projects():
    """Test projects endpoint"""
    try:
        response = requests.get(f'{API_BASE}/projects')
        if response.status_code == 200:
            projects = response.json()
            print(f"✅ Projects endpoint: Found {len(projects)} projects")
            for project in projects[:3]:  # Show first 3
                print(f"  - {project['project_name']} (ID: {project['id']})")
            return projects
        else:
            print(f"❌ Projects endpoint failed: {response.status_code}")
            return []
    except Exception as e:
        print(f"❌ Projects endpoint error: {e}")
        return []

def test_routes(project_id):
    """Test routes endpoint"""
    try:
        response = requests.get(f'{API_BASE}/projects/{project_id}/routes')
        if response.status_code == 200:
            routes_data = response.json()
            routes = routes_data.get('routes', [])
            print(f"✅ Routes endpoint: Found {len(routes)} routes for project {project_id}")
            for route in routes:
                print(f"  - Route {route['id']}: {route.get('route_name', 'Unnamed')}")
            return routes
        else:
            print(f"❌ Routes endpoint failed: {response.status_code} - {response.text}")
            return []
    except Exception as e:
        print(f"❌ Routes endpoint error: {e}")
        return []

def main():
    print("Testing API endpoints...")
    
    # Test health
    if not test_health():
        print("❌ API server not responding")
        return
    
    # Test projects
    projects = test_projects()
    if not projects:
        print("❌ No projects found")
        return
    
    # Test routes for first project
    project_id = projects[0]['id']
    routes = test_routes(project_id)
    
    print(f"\n🎉 API testing complete!")
    print(f"   - {len(projects)} projects available")
    print(f"   - {len(routes)} routes in first project")

if __name__ == '__main__':
    main()
