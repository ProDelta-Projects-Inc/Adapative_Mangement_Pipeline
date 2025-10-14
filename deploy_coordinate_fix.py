#!/usr/bin/env python3
"""
Deploy the coordinate-fixed raster sampling function
"""

import psycopg2
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def get_db_connection():
    """Get database connection"""
    try:
        conn = psycopg2.connect(
            host=os.getenv('DB_HOST', 'localhost'),
            database=os.getenv('DB_NAME', 'pipeline_projects'),
            user=os.getenv('DB_USER', 'postgres'),
            password=os.getenv('DB_PASSWORD', 'your_password_here')
        )
        return conn
    except Exception as e:
        print(f"❌ Database connection failed: {e}")
        return None

def deploy_coordinate_fix():
    """Deploy the coordinate-fixed function"""
    conn = get_db_connection()
    if not conn:
        return False
    
    try:
        # Read the SQL file
        with open('coordinate_fix_sampling.sql', 'r', encoding='utf-8') as f:
            sql_content = f.read()
        
        cursor = conn.cursor()
        cursor.execute(sql_content)
        conn.commit()
        
        print("✅ Coordinate-fixed raster sampling function deployed successfully")
        
        cursor.close()
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Error deploying function: {e}")
        return False

def test_coordinate_transformation():
    """Test the coordinate transformation"""
    conn = get_db_connection()
    if not conn:
        return
    
    try:
        cursor = conn.cursor()
        
        print("\n🧪 Testing coordinate transformation...")
        cursor.execute("SELECT * FROM test_coordinate_transformation(4);")
        
        results = cursor.fetchall()
        if results:
            print("   Sample coordinate transformations:")
            for result in results:
                kp_value, longitude, latitude, bc_x, bc_y, utm_x, utm_y, nts_tile, coord_check = result
                print(f"   KP {kp_value}: NTS {nts_tile}")
                print(f"     WGS84: ({longitude:.6f}, {latitude:.6f})")
                print(f"     BC Albers (3005): ({bc_x:.2f}, {bc_y:.2f})")
                print(f"     UTM Zone 9N (3156): ({utm_x:.2f}, {utm_y:.2f})")
                print()
        else:
            print("❌ No coordinate transformation results")
        
        cursor.close()
        conn.close()
        
    except Exception as e:
        print(f"❌ Error testing coordinates: {e}")

def main():
    """Main function"""
    print("🔧 DEPLOYING COORDINATE-FIXED RASTER SAMPLING")
    print("=" * 50)
    print("Fixing coordinate system mismatch:")
    print("  KP Points: EPSG:3005 (BC Albers)")
    print("  Rasters:   EPSG:3156 (UTM Zone 9N)")
    print("  Solution:  Transform 3005 → 3156")
    
    # Deploy function
    if deploy_coordinate_fix():
        # Test coordinate transformation
        test_coordinate_transformation()
        
        print("\n🎯 READY TO TEST:")
        print("1. Test in database: SELECT * FROM genesis_terrain_sampling_analysis(4, 10.0);")
        print("2. Or click 'Run Analysis' in Pipeline_Analysis_R1.html")
        print("3. Check results: SELECT COUNT(*), COUNT(elevation_m) FROM pipeline_terrain_analysis WHERE route_id = 4;")

if __name__ == "__main__":
    main()
