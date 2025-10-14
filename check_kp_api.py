#!/usr/bin/env python3
"""
Check available API endpoints for KP data and vector analysis
"""
import requests

API_BASE = 'http://localhost:5001/api'

def check_kp_endpoints():
    """Check what KP and analysis endpoints are available"""
    print("🔍 Checking KP Data API Endpoints")
    print("=" * 50)
    
    # Test various possible endpoints
    endpoints_to_test = [
        '/projects/4/routes/4/kp-points',
        '/projects/4/routes/4/analysis',
        '/projects/4/routes/4/vector-analysis',
        '/projects/4/kp-points',
        '/projects/4/analysis',
        '/routes/4/kp-points',
        '/routes/4/analysis',
        '/kp-points/route/4',
        '/analysis/route/4',
    ]
    
    for endpoint in endpoints_to_test:
        try:
            response = requests.get(f'{API_BASE}{endpoint}', timeout=5)
            print(f"{endpoint}: {response.status_code}")
            
            if response.status_code == 200:
                data = response.json()
                print(f"   ✅ SUCCESS - Keys: {list(data.keys())}")
                
                # Check for KP data structure
                if 'kp_points' in data:
                    kp_points = data['kp_points']
                    if kp_points:
                        print(f"   📍 KP Points: {len(kp_points)}")
                        first_kp = kp_points[0]
                        print(f"   Sample KP: {list(first_kp.keys())}")
                
                # Check for vector analysis
                if 'vector_analysis' in data:
                    vector_data = data['vector_analysis']
                    if vector_data:
                        print(f"   📐 Vector Analysis: {len(vector_data)}")
                        first_vector = vector_data[0]
                        print(f"   Sample Vector: {list(first_vector.keys())}")
                        
        except Exception as e:
            print(f"{endpoint}: ERROR - {e}")
    
    print(f"\n🔍 Checking database tables...")
    # Also check what we know from the database structure
    print("Expected tables based on system design:")
    print("   • pipeline_kp_points - KP locations every 10m")
    print("   • pipeline_vector_analysis - azimuth, deflection angles")
    print("   • pipeline_sample_areas - Voronoi polygons")

if __name__ == '__main__':
    check_kp_endpoints()
