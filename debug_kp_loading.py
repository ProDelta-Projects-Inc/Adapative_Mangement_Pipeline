#!/usr/bin/env python3
"""
Debug KP loading issues
"""
import requests

API_BASE = 'http://localhost:5001/api'

def debug_kp_loading():
    """Debug the KP loading process"""
    print("🐛 DEBUGGING KP LOADING")
    print("=" * 50)
    
    # Test the exact URL that the frontend would use
    project_id = 4
    route_id = 4  # First route that should be auto-selected
    
    url = f'{API_BASE}/projects/{project_id}/routes/{route_id}/kp-points'
    print(f"🔗 Testing URL: {url}")
    
    try:
        response = requests.get(url)
        print(f"📡 Response status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Success! Response keys: {list(data.keys())}")
            
            kp_points = data.get('kp_points', [])
            print(f"📍 KP points count: {len(kp_points)}")
            
            if kp_points:
                first_kp = kp_points[0]
                print(f"🔍 First KP point structure:")
                for key, value in first_kp.items():
                    print(f"   {key}: {value} ({type(value)})")
                
                # Check coordinates
                if 'longitude' in first_kp and 'latitude' in first_kp:
                    print(f"🌍 Coordinates: {first_kp['longitude']}, {first_kp['latitude']}")
                
                # Check deflection angles
                deflection_count = 0
                for kp in kp_points[:100]:  # Check first 100
                    deflection = kp.get('deflection_angle')
                    if deflection and deflection != '0.00':
                        deflection_count += 1
                
                print(f"📐 KP points with non-zero deflection (first 100): {deflection_count}")
                
        else:
            print(f"❌ Error: {response.status_code}")
            print(f"Response text: {response.text}")
            
    except Exception as e:
        print(f"❌ Exception: {e}")

def show_debug_instructions():
    """Show debugging instructions"""
    print(f"\n🔧 DEBUGGING STEPS:")
    print(f"1. Refresh browser (F5)")
    print(f"2. Open Developer Console (F12)")
    print(f"3. Select 'Fort Mac Test (2024)' project")
    print(f"4. Look for these console messages:")
    print(f"   - 'Auto-loading KP data for route 4...'")
    print(f"   - '🔄 Loading KP data for route 4 from: ...'")
    print(f"   - '📡 KP API Response status: 200'")
    print(f"   - '✅ Loaded 2642 KP points for route 4'")
    print(f"   - '🎯 Creating KP markers for route 4...'")
    print(f"5. If any step fails, check the error messages")

if __name__ == '__main__':
    debug_kp_loading()
    show_debug_instructions()
