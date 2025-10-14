#!/usr/bin/env python3
"""
Debug why the terrain sampling didn't work
"""
import psycopg2
import os
from dotenv import load_dotenv

load_dotenv()

def get_db_connection():
    return psycopg2.connect(
        host=os.getenv('DB_HOST', 'localhost'),
        port=os.getenv('DB_PORT', '5432'),
        database=os.getenv('DB_NAME', 'pipeline_analysis'),
        user=os.getenv('DB_USER', 'postgres'),
        password=os.getenv('DB_PASSWORD', 'your_password')
    )

def check_function_exists():
    """Check if the updated function exists"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    print("🔍 CHECKING FUNCTION STATUS")
    print("=" * 60)
    
    try:
        cursor.execute("""
            SELECT EXISTS (
                SELECT 1 FROM pg_proc 
                WHERE proname = 'run_terrain_sampling_analysis'
            );
        """)
        
        exists = cursor.fetchone()[0]
        print(f"Function exists: {exists}")
        
        if exists:
            # Check when it was last updated
            cursor.execute("""
                SELECT pg_get_functiondef(oid) 
                FROM pg_proc 
                WHERE proname = 'run_terrain_sampling_analysis';
            """)
            
            func_def = cursor.fetchone()[0]
            if 'pipeline_kp_points' in func_def:
                print("✅ Function uses existing KP points")
            else:
                print("❌ Function doesn't use existing KP points")
                
            if 'kp_point_id' in func_def:
                print("✅ Function links to KP point IDs")
            else:
                print("❌ Function doesn't link to KP point IDs")
        
        return exists
        
    except Exception as e:
        print(f"❌ Error checking function: {e}")
        return False
    finally:
        cursor.close()
        conn.close()

def check_terrain_data():
    """Check current state of terrain analysis table"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    print(f"\n📊 CHECKING TERRAIN DATA")
    print("=" * 60)
    
    try:
        # Check total records
        cursor.execute("SELECT COUNT(*) FROM pipeline_terrain_analysis;")
        total_count = cursor.fetchone()[0]
        print(f"Total terrain records: {total_count}")
        
        # Check records for route 4
        cursor.execute("SELECT COUNT(*) FROM pipeline_terrain_analysis WHERE route_id = 4;")
        route4_count = cursor.fetchone()[0]
        print(f"Route 4 terrain records: {route4_count}")
        
        # Check recent records
        cursor.execute("""
            SELECT COUNT(*) FROM pipeline_terrain_analysis 
            WHERE sampled_at > NOW() - INTERVAL '1 hour';
        """)
        recent_count = cursor.fetchone()[0]
        print(f"Records from last hour: {recent_count}")
        
        # Show sample data if any exists
        if route4_count > 0:
            cursor.execute("""
                SELECT kp_value, elevation_m, slope_degrees, sampled_at
                FROM pipeline_terrain_analysis 
                WHERE route_id = 4 
                ORDER BY sampled_at DESC 
                LIMIT 3;
            """)
            
            recent_data = cursor.fetchall()
            print(f"\nMost recent Route 4 data:")
            for kp, elev, slope, timestamp in recent_data:
                print(f"   KP {kp}: Elev {elev}m, Slope {slope}° at {timestamp}")
        
    except Exception as e:
        print(f"❌ Error checking terrain data: {e}")
    
    finally:
        cursor.close()
        conn.close()

def test_function_manually():
    """Try to run the function manually to see what happens"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    print(f"\n🧪 TESTING FUNCTION MANUALLY")
    print("=" * 60)
    
    try:
        print("Attempting to run terrain analysis for Route 4...")
        
        # Run the function
        cursor.execute("SELECT * FROM run_terrain_sampling_analysis(4, 10.0);")
        result = cursor.fetchone()
        
        if result:
            success, points_created, nts_tiles, elevation_samples, slope_samples, aspect_samples, time_seconds, message = result
            print(f"✅ Function executed:")
            print(f"   Success: {success}")
            print(f"   Points processed: {points_created}")
            print(f"   NTS tiles: {nts_tiles}")
            print(f"   Elevation samples: {elevation_samples}")
            print(f"   Processing time: {time_seconds:.2f}s")
            print(f"   Message: {message}")
            
            # Check if data was actually inserted
            cursor.execute("SELECT COUNT(*) FROM pipeline_terrain_analysis WHERE route_id = 4;")
            actual_count = cursor.fetchone()[0]
            print(f"   Actual records in table: {actual_count}")
            
            if actual_count != points_created:
                print(f"⚠️  Mismatch: Function says {points_created} but table has {actual_count}")
            
        else:
            print("❌ Function returned no result")
            
    except Exception as e:
        print(f"❌ Function execution failed: {e}")
        print(f"   Error type: {type(e).__name__}")
        
        # Check if it's a missing KP points issue
        if "No KP points found" in str(e):
            print("💡 Issue: No KP points found for route 4")
            
            # Check KP points
            cursor.execute("SELECT COUNT(*) FROM pipeline_kp_points WHERE route_id = 4;")
            kp_count = cursor.fetchone()[0]
            print(f"   Actual KP points for route 4: {kp_count}")
    
    finally:
        cursor.close()
        conn.close()

def check_api_logs():
    """Check what the frontend might have encountered"""
    print(f"\n🌐 FRONTEND/API TROUBLESHOOTING")
    print("=" * 60)
    print("Common issues:")
    print("1. ❌ Function not updated - run kp_based_terrain_sampling.sql")
    print("2. ❌ API server not restarted - restart pipeline_project_api.py")
    print("3. ❌ Frontend cache - refresh browser page")
    print("4. ❌ Database connection issue - check .env file")
    print("5. ❌ Function error - check PostgreSQL logs")
    
    print(f"\nTo check API server:")
    print("- Look at terminal running pipeline_project_api.py")
    print("- Check for error messages when clicking 'Run Analysis'")
    print("- Verify API endpoint: http://localhost:5001/api/health")

def main():
    print("🚨 DEBUGGING TERRAIN SAMPLING FAILURE")
    print("=" * 60)
    
    function_exists = check_function_exists()
    check_terrain_data()
    
    if function_exists:
        test_function_manually()
    else:
        print("❌ Function doesn't exist - need to run kp_based_terrain_sampling.sql")
    
    check_api_logs()
    
    print(f"\n💡 NEXT STEPS:")
    print("=" * 60)
    print("1. If function failed, run: kp_based_terrain_sampling.sql in pgAdmin")
    print("2. If API error, restart: python pipeline_project_api.py")
    print("3. If frontend error, check browser console (F12)")
    print("4. Try manual function test in pgAdmin:")
    print("   SELECT * FROM run_terrain_sampling_analysis(4, 10.0);")

if __name__ == "__main__":
    main()
