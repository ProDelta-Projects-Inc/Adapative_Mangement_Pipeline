#!/usr/bin/env python3
"""
Check the existing pipeline_terrain_analysis table structure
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

def check_table_structure():
    """Check the structure of the existing pipeline_terrain_analysis table"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        print("🔍 CHECKING EXISTING TABLE STRUCTURE")
        print("=" * 60)
        
        # Get table structure
        cursor.execute("""
            SELECT 
                column_name,
                data_type,
                is_nullable,
                column_default
            FROM information_schema.columns 
            WHERE table_name = 'pipeline_terrain_analysis'
            ORDER BY ordinal_position;
        """)
        
        columns = cursor.fetchall()
        
        if columns:
            print("✅ pipeline_terrain_analysis table structure:")
            print("-" * 60)
            for col_name, data_type, nullable, default in columns:
                nullable_str = "NULL" if nullable == "YES" else "NOT NULL"
                default_str = f" DEFAULT {default}" if default else ""
                print(f"   {col_name:<25} {data_type:<15} {nullable_str}{default_str}")
        else:
            print("❌ pipeline_terrain_analysis table not found!")
            return False
        
        # Check current data count
        cursor.execute("SELECT COUNT(*) FROM pipeline_terrain_analysis;")
        count = cursor.fetchone()[0]
        print(f"\n📊 Current records: {count}")
        
        # Check if there's data for route 4
        cursor.execute("SELECT COUNT(*) FROM pipeline_terrain_analysis WHERE route_id = 4;")
        route4_count = cursor.fetchone()[0]
        print(f"📊 Records for route 4: {route4_count}")
        
        # Show sample data if any exists
        if count > 0:
            cursor.execute("""
                SELECT route_id, kp_value, elevation_m, slope_degrees, slope_aspect_degrees 
                FROM pipeline_terrain_analysis 
                ORDER BY route_id, kp_value 
                LIMIT 5;
            """)
            
            sample_data = cursor.fetchall()
            print(f"\n📋 Sample data (first 5 records):")
            print("-" * 60)
            for route_id, kp, elev, slope, aspect in sample_data:
                print(f"   Route {route_id}: KP {kp}, Elev {elev}m, Slope {slope}°, Aspect {aspect}°")
        
        return True
        
    except Exception as e:
        print(f"❌ Error checking table: {e}")
        return False
    
    finally:
        cursor.close()
        conn.close()

def check_route_4_details():
    """Get details about route 4 for testing"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        print(f"\n🛣️  ROUTE 4 DETAILS FOR TESTING")
        print("=" * 60)
        
        cursor.execute("""
            SELECT 
                r.id,
                r.route_name,
                p.project_name,
                p.id as project_id,
                ST_Length(COALESCE(r.geom_albers, ST_Transform(r.geom, 3005))) / 1000.0 as length_km,
                ST_NumPoints(r.geom) as geometry_points
            FROM pipeline_routes r
            JOIN pipeline_projects p ON r.project_id = p.id
            WHERE r.id = 4;
        """)
        
        route_info = cursor.fetchone()
        if route_info:
            route_id, route_name, project_name, project_id, length_km, geom_points = route_info
            print(f"✅ Route Information:")
            print(f"   Route ID: {route_id}")
            print(f"   Route Name: {route_name}")
            print(f"   Project ID: {project_id}")
            print(f"   Project Name: {project_name}")
            print(f"   Length: {length_km:.2f} km")
            print(f"   Geometry Points: {geom_points}")
            
            # Calculate expected sample points at 100m intervals
            expected_samples = int(length_km * 1000 / 100)
            print(f"   Expected samples (100m): ~{expected_samples}")
            
            return True
        else:
            print("❌ Route 4 not found!")
            return False
            
    except Exception as e:
        print(f"❌ Error getting route details: {e}")
        return False
    
    finally:
        cursor.close()
        conn.close()

def main():
    print("🧪 PREPARING FOR FULL TERRAIN ANALYSIS TEST")
    print("=" * 60)
    
    if check_table_structure() and check_route_4_details():
        print(f"\n✅ READY FOR FULL TEST!")
        print("=" * 60)
        print("Next steps:")
        print("1. Run the updated terrain function")
        print("2. Execute terrain analysis for route 4")
        print("3. Verify data appears in pipeline_terrain_analysis table")
    else:
        print(f"\n❌ NOT READY - Fix issues above first")

if __name__ == "__main__":
    main()
