#!/usr/bin/env python3
"""
Debug why terrain analysis data is not appearing in the database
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

def check_tables_exist():
    """Check if the required tables exist"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    tables_to_check = [
        'pipeline_terrain_analysis',
        'pipeline_sample_points',
        'pipeline_routes',
        'pipeline_projects'
    ]
    
    print("🔍 CHECKING TABLE EXISTENCE")
    print("=" * 50)
    
    for table in tables_to_check:
        try:
            cursor.execute(f"""
                SELECT EXISTS (
                    SELECT FROM information_schema.tables 
                    WHERE table_name = '{table}'
                );
            """)
            exists = cursor.fetchone()[0]
            
            if exists:
                cursor.execute(f"SELECT COUNT(*) FROM {table};")
                count = cursor.fetchone()[0]
                print(f"✅ {table}: EXISTS ({count} records)")
            else:
                print(f"❌ {table}: MISSING")
                
        except Exception as e:
            print(f"❌ {table}: ERROR - {e}")
    
    cursor.close()
    conn.close()

def check_route_data():
    """Check if route 4 exists and has data"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    print("\n🛣️  CHECKING ROUTE DATA")
    print("=" * 50)
    
    try:
        # Check if route 4 exists
        cursor.execute("""
            SELECT r.id, r.route_name, p.project_name, 
                   ST_Length(COALESCE(r.geom_albers, ST_Transform(r.geom, 3005))) / 1000.0 as length_km
            FROM pipeline_routes r
            JOIN pipeline_projects p ON r.project_id = p.id
            WHERE r.id = 4;
        """)
        
        route = cursor.fetchone()
        if route:
            route_id, route_name, project_name, length_km = route
            print(f"✅ Route 4 found:")
            print(f"   Name: {route_name}")
            print(f"   Project: {project_name}")
            print(f"   Length: {length_km:.2f} km")
        else:
            print("❌ Route 4 not found!")
            
            # Show available routes
            cursor.execute("""
                SELECT r.id, r.route_name, p.project_name
                FROM pipeline_routes r
                JOIN pipeline_projects p ON r.project_id = p.id
                ORDER BY r.id;
            """)
            
            routes = cursor.fetchall()
            print(f"\n📋 Available routes:")
            for r_id, r_name, p_name in routes:
                print(f"   Route {r_id}: {r_name} (Project: {p_name})")
                
    except Exception as e:
        print(f"❌ Error checking route data: {e}")
    
    cursor.close()
    conn.close()

def test_function_manually():
    """Test the terrain analysis function manually"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    print("\n🧪 TESTING FUNCTION MANUALLY")
    print("=" * 50)
    
    try:
        # First check if function exists
        cursor.execute("""
            SELECT EXISTS (
                SELECT 1 FROM pg_proc 
                WHERE proname = 'run_terrain_sampling_analysis'
            );
        """)
        
        exists = cursor.fetchone()[0]
        if not exists:
            print("❌ Function run_terrain_sampling_analysis does not exist!")
            return
        
        print("✅ Function exists, testing with route 4...")
        
        # Test the function
        cursor.execute("""
            SELECT * FROM run_terrain_sampling_analysis(4, 100.0);
        """)
        
        result = cursor.fetchone()
        if result:
            success, points_created, nts_tiles, elevation_samples, slope_samples, aspect_samples, time_seconds, message = result
            print(f"✅ Function executed successfully:")
            print(f"   Success: {success}")
            print(f"   Points created: {points_created}")
            print(f"   NTS tiles: {nts_tiles}")
            print(f"   Elevation samples: {elevation_samples}")
            print(f"   Processing time: {time_seconds:.2f}s")
            print(f"   Message: {message}")
            
            # Check if data was actually inserted
            cursor.execute("SELECT COUNT(*) FROM pipeline_terrain_analysis WHERE route_id = 4;")
            terrain_count = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM pipeline_sample_points WHERE route_id = 4;")
            sample_count = cursor.fetchone()[0]
            
            print(f"\n📊 Data in tables after function:")
            print(f"   pipeline_terrain_analysis: {terrain_count} records")
            print(f"   pipeline_sample_points: {sample_count} records")
            
        else:
            print("❌ Function returned no result")
            
    except Exception as e:
        print(f"❌ Error testing function: {e}")
        print(f"   Error details: {type(e).__name__}")
    
    cursor.close()
    conn.close()

def check_function_definition():
    """Check the current function definition"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    print("\n📋 CHECKING FUNCTION DEFINITION")
    print("=" * 50)
    
    try:
        cursor.execute("""
            SELECT pg_get_functiondef(oid) 
            FROM pg_proc 
            WHERE proname = 'run_terrain_sampling_analysis';
        """)
        
        definition = cursor.fetchone()
        if definition:
            func_def = definition[0]
            # Show first 500 characters
            print("✅ Function definition found:")
            print(f"   {func_def[:500]}...")
            
            # Check if it creates tables
            if 'CREATE TABLE' in func_def:
                print("✅ Function includes table creation")
            else:
                print("⚠️  Function may not create tables")
                
        else:
            print("❌ Function definition not found")
            
    except Exception as e:
        print(f"❌ Error checking function definition: {e}")
    
    cursor.close()
    conn.close()

def main():
    print("🔍 TERRAIN ANALYSIS DEBUG")
    print("=" * 50)
    
    check_tables_exist()
    check_route_data()
    test_function_manually()
    check_function_definition()
    
    print("\n💡 RECOMMENDATIONS:")
    print("=" * 50)
    print("1. If route 4 doesn't exist, try with an existing route")
    print("2. If function fails, check PostgreSQL logs")
    print("3. If tables are missing, run the terrain_sampling_function.sql script")
    print("4. Check if the function actually inserts data vs just returns results")

if __name__ == "__main__":
    main()
