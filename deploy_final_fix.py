#!/usr/bin/env python3
"""
Deploy and test the final raster sampling fix
"""

import psycopg2
from psycopg2.extras import RealDictCursor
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

def deploy_final_fix():
    """Deploy the final fixed function"""
    conn = get_db_connection()
    if not conn:
        return False
    
    try:
        # Read the SQL file
        with open('final_raster_fix.sql', 'r', encoding='utf-8') as f:
            sql_content = f.read()
        
        cursor = conn.cursor()
        cursor.execute(sql_content)
        conn.commit()
        
        print("✅ Final raster sampling fix deployed successfully")
        
        cursor.close()
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Error deploying fix: {e}")
        return False

def test_file_paths():
    """Test different file path formats"""
    conn = get_db_connection()
    if not conn:
        return
    
    try:
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        
        print("\n🧪 Testing GDAL file path formats...")
        cursor.execute("SELECT * FROM test_gdal_file_paths();")
        
        results = cursor.fetchall()
        for result in results:
            status = "✅" if result['can_load'] else "❌"
            print(f"{status} {result['path_format']}")
            if not result['can_load']:
                print(f"    Error: {result['error_message']}")
        
        cursor.close()
        conn.close()
        
    except Exception as e:
        print(f"❌ Error testing file paths: {e}")

def run_test_analysis():
    """Run the test analysis with first 10 points"""
    conn = get_db_connection()
    if not conn:
        return
    
    try:
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        
        print("\n🚀 Running test analysis (first 10 points)...")
        cursor.execute("SELECT * FROM genesis_terrain_sampling_analysis(4, 10.0);")
        
        result = cursor.fetchone()
        if result:
            print(f"   Success: {result['success']}")
            print(f"   Points Processed: {result['sample_points_created']}")
            print(f"   Elevation Samples: {result['elevation_samples']}")
            print(f"   Slope Samples: {result['slope_samples']}")
            print(f"   Aspect Samples: {result['slope_aspect_samples']}")
            print(f"   Processing Time: {result['processing_time_seconds']:.2f} seconds")
            print(f"   Summary: {result['summary_message']}")
            
            if result['elevation_samples'] > 0:
                print("🎉 SUCCESS! Raster sampling is now working!")
                
                # Show sample data
                cursor.execute("""
                    SELECT kp_value, elevation_m, slope_degrees, slope_aspect_degrees, slope_aspect_cardinal
                    FROM pipeline_terrain_analysis 
                    WHERE route_id = 4 AND elevation_m IS NOT NULL
                    ORDER BY kp_value 
                    LIMIT 5;
                """)
                
                samples = cursor.fetchall()
                if samples:
                    print("\n📊 Sample terrain data:")
                    for sample in samples:
                        print(f"   KP {sample['kp_value']}: Elev={sample['elevation_m']}m, Slope={sample['slope_degrees']}°, Aspect={sample['slope_aspect_degrees']}° ({sample['slope_aspect_cardinal']})")
            else:
                print("⚠️  Still no elevation samples - check the logs for details")
        
        cursor.close()
        conn.close()
        
    except Exception as e:
        print(f"❌ Error running test analysis: {e}")

def main():
    """Main function"""
    print("🔧 DEPLOYING FINAL RASTER SAMPLING FIX")
    print("=" * 50)
    print("Fixes applied:")
    print("1. ✅ Coordinate system transformation (EPSG:3005 → EPSG:3156)")
    print("2. ✅ GDAL file path format correction")
    print("3. ✅ Expanded NTS tile boundaries for your route location")
    print("4. ✅ Multiple sampling approaches (fallback methods)")
    print("5. ✅ Detailed logging for debugging")
    
    # Deploy function
    if deploy_final_fix():
        # Test file paths
        test_file_paths()
        
        # Run test analysis
        run_test_analysis()
        
        print(f"\n🎯 NEXT STEPS:")
        print("1. If successful, click 'Run Analysis' in Pipeline_Analysis_R1.html")
        print("2. Check results in pgAdmin: SELECT * FROM pipeline_terrain_analysis WHERE route_id = 4;")
        print("3. If still NULL, we may need to check raster coordinate systems or coverage")

if __name__ == "__main__":
    main()
