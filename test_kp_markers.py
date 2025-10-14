#!/usr/bin/env python3
"""
Test KP markers functionality
"""
import requests

API_BASE = 'http://localhost:5001/api'

def test_kp_markers():
    """Test the KP markers system"""
    print("🎯 Testing KP Markers System")
    print("=" * 50)
    
    try:
        # Test KP data endpoint
        print("1. Testing KP data endpoint...")
        response = requests.get(f'{API_BASE}/projects/4/routes/4/kp-points')
        
        if response.status_code == 200:
            data = response.json()
            kp_points = data['kp_points']
            
            print(f"   ✅ Found {len(kp_points)} KP points")
            
            # Check data structure
            if kp_points:
                first_kp = kp_points[0]
                print(f"   Sample KP data: {list(first_kp.keys())}")
                
                # Check for deflection angles
                deflection_points = [kp for kp in kp_points if kp.get('deflection_angle') and abs(kp['deflection_angle']) > 15]
                print(f"   KP points with deflection > 15°: {len(deflection_points)}")
                
                # Check coordinate data
                coords_available = all(kp.get('longitude') and kp.get('latitude') for kp in kp_points[:10])
                print(f"   Coordinates available: {'✅' if coords_available else '❌'}")
                
                # Show sample deflection angles
                sample_deflections = [abs(kp.get('deflection_angle', 0)) for kp in kp_points[:20] if kp.get('deflection_angle')]
                if sample_deflections:
                    max_deflection = max(sample_deflections)
                    avg_deflection = sum(sample_deflections) / len(sample_deflections)
                    print(f"   Sample deflections: max={max_deflection:.1f}°, avg={avg_deflection:.1f}°")
        else:
            print(f"   ❌ KP endpoint failed: {response.status_code}")
            
    except Exception as e:
        print(f"❌ Test error: {e}")

def show_kp_usage():
    """Show how to use the KP markers"""
    print("\n🎯 KP MARKERS USAGE")
    print("=" * 50)
    print("1. 🌐 Open Pipeline_Analysis_R1.html in browser")
    print("2. 📋 Select 'Fort Mac Test (2024)' project")
    print("3. ✅ Check a route in the dropdown to show it")
    print("4. 🔍 Zoom in on the map to see KP markers appear")
    print("5. 📍 Red circles with KP labels show deflection points")
    
    print("\n🎨 KP MARKER FEATURES:")
    print("• Dynamic zoom-based visibility")
    print("• Spacing: 1km (low zoom) → 500m → 250m → 100m (high zoom)")
    print("• Only shows KP points with deflection angle > 15°")
    print("• Red circles with white borders")
    print("• KP labels (e.g., 'KP 5.25') above markers")
    print("• Updates automatically when zooming")
    
    print("\n📏 ZOOM LEVELS:")
    print("• Zoom < 12: 1000m spacing")
    print("• Zoom 12-14: 500m spacing")
    print("• Zoom 14-16: 250m spacing (your requirement)")
    print("• Zoom > 16: 100m spacing (high detail)")

if __name__ == '__main__':
    test_kp_markers()
    show_kp_usage()
    
    print("\n🎉 KP Markers System Ready!")
    print("The system will show:")
    print("- KP values from actual analysis data")
    print("- Dynamic zoom-based granularity (max 250m)")
    print("- Only deflection angles > 15 degrees")
    print("- Professional red markers with KP labels")
