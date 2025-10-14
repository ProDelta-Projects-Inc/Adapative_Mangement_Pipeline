#!/usr/bin/env python3
"""
Check deflection angle data types
"""
import requests

API_BASE = 'http://localhost:5001/api'

def check_deflection_data():
    """Check the deflection angle data"""
    print("🔍 Checking Deflection Angle Data")
    print("=" * 50)
    
    try:
        response = requests.get(f'{API_BASE}/projects/4/routes/4/kp-points')
        
        if response.status_code == 200:
            data = response.json()
            kp_points = data['kp_points']
            
            print(f"Total KP points: {len(kp_points)}")
            
            # Check first 10 points
            print("\nFirst 10 KP points deflection data:")
            for i, kp in enumerate(kp_points[:10]):
                deflection = kp.get('deflection_angle')
                print(f"  KP {i+1}: deflection_angle = {deflection} (type: {type(deflection)})")
                
            # Count valid deflection angles
            valid_deflections = []
            null_count = 0
            
            for kp in kp_points:
                deflection = kp.get('deflection_angle')
                if deflection is None:
                    null_count += 1
                else:
                    try:
                        deflection_float = float(deflection)
                        valid_deflections.append(deflection_float)
                    except (ValueError, TypeError):
                        print(f"Invalid deflection: {deflection} (type: {type(deflection)})")
            
            print(f"\nDeflection angle statistics:")
            print(f"  Null/None values: {null_count}")
            print(f"  Valid numeric values: {len(valid_deflections)}")
            
            if valid_deflections:
                significant_deflections = [abs(d) for d in valid_deflections if abs(d) > 15]
                print(f"  Deflections > 15°: {len(significant_deflections)}")
                
                if significant_deflections:
                    print(f"  Max deflection: {max(significant_deflections):.2f}°")
                    print(f"  Avg significant deflection: {sum(significant_deflections)/len(significant_deflections):.2f}°")
                    
                    # Show some examples
                    print(f"\nSample significant deflections:")
                    for i, d in enumerate(significant_deflections[:5]):
                        print(f"    {d:.2f}°")
                        
        else:
            print(f"API error: {response.status_code}")
            
    except Exception as e:
        print(f"Error: {e}")

if __name__ == '__main__':
    check_deflection_data()
