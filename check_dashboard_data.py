#!/usr/bin/env python3
"""
Quick check for dashboard data availability
"""

import requests
import json

def check_api_endpoints():
    """Check the specific endpoints the dashboard uses"""
    base_url = "http://localhost:5001/api"
    
    print("🔍 Checking Dashboard API Endpoints")
    print("=" * 50)
    
    # 1. Check projects
    try:
        response = requests.get(f"{base_url}/projects")
        if response.status_code == 200:
            projects = response.json()
            print(f"✅ Projects endpoint: {len(projects)} projects found")
            
            if len(projects) > 0:
                project = projects[0]
                project_id = project['id']
                print(f"   First project: ID={project_id}, Name='{project.get('project_name', 'N/A')}'")
                
                # 2. Check routes for first project
                try:
                    routes_response = requests.get(f"{base_url}/projects/{project_id}/routes")
                    if routes_response.status_code == 200:
                        routes_data = routes_response.json()
                        routes = routes_data.get('routes', routes_data) if isinstance(routes_data, dict) else routes_data
                        print(f"✅ Routes endpoint: {len(routes)} routes found for project {project_id}")
                        
                        if len(routes) > 0:
                            route = routes[0]
                            route_id = route['id']
                            print(f"   First route: ID={route_id}, Name='{route.get('route_name', 'N/A')}'")
                            
                            # 3. Check KP points for first route
                            try:
                                kp_response = requests.get(f"{base_url}/projects/{project_id}/routes/{route_id}/kp-points")
                                if kp_response.status_code == 200:
                                    kp_data = kp_response.json()
                                    kp_points = kp_data.get('kp_points', [])
                                    print(f"✅ KP Points endpoint: {len(kp_points)} KP points found")
                                    
                                    if len(kp_points) > 0:
                                        kp = kp_points[0]
                                        print(f"   First KP: {kp.get('kp_formatted', 'N/A')}, Value={kp.get('kp_value', 'N/A')}")
                                        print(f"   Coordinates: lat={kp.get('latitude', 'N/A')}, lng={kp.get('longitude', 'N/A')}")
                                    else:
                                        print("❌ No KP points found - this is likely the main issue!")
                                else:
                                    print(f"❌ KP Points endpoint error: {kp_response.status_code}")
                                    print(f"   Response: {kp_response.text[:200]}")
                            except Exception as e:
                                print(f"❌ KP Points endpoint failed: {e}")
                        else:
                            print("❌ No routes found - dashboard needs routes with KML data!")
                    else:
                        print(f"❌ Routes endpoint error: {routes_response.status_code}")
                        print(f"   Response: {routes_response.text[:200]}")
                except Exception as e:
                    print(f"❌ Routes endpoint failed: {e}")
            else:
                print("❌ No projects found - dashboard needs at least one project!")
        else:
            print(f"❌ Projects endpoint error: {response.status_code}")
            print(f"   Response: {response.text[:200]}")
    except Exception as e:
        print(f"❌ Projects endpoint failed: {e}")
    
    print("\n" + "=" * 50)
    print("🎯 Dashboard Requirements:")
    print("   1. At least 1 project in pipeline_projects table")
    print("   2. At least 1 route with uploaded KML in pipeline_routes table")
    print("   3. Generated KP points in pipeline_kp_points table")
    print("\n💡 If missing data:")
    print("   - Use pipeline_frontend.html to create projects and upload KML")
    print("   - Use Pipeline_Analysis_R1.html to generate KP points")

if __name__ == "__main__":
    check_api_endpoints()
