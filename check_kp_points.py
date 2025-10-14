#!/usr/bin/env python3
"""
Check existing KP points in the database for terrain sampling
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

def check_kp_tables():
    """Check what KP-related tables exist"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    print("🔍 CHECKING KP-RELATED TABLES")
    print("=" * 60)
    
    # Check for KP-related tables
    kp_tables = [
        'pipeline_kp_points',
        'pipeline_kp_data', 
        'kp_points',
        'pipeline_sample_areas'
    ]
    
    existing_tables = []
    
    for table in kp_tables:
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
                print(f"✅ {table}: {count} records")
                existing_tables.append(table)
                
                # Show sample data
                if count > 0:
                    cursor.execute(f"""
                        SELECT column_name 
                        FROM information_schema.columns 
                        WHERE table_name = '{table}' 
                        ORDER BY ordinal_position 
                        LIMIT 10;
                    """)
                    columns = [row[0] for row in cursor.fetchall()]
                    print(f"   Columns: {', '.join(columns)}")
            else:
                print(f"❌ {table}: Not found")
                
        except Exception as e:
            print(f"❌ {table}: Error - {e}")
    
    cursor.close()
    conn.close()
    return existing_tables

def check_route_4_kp_data():
    """Check KP data specifically for route 4"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    print(f"\n🛣️  ROUTE 4 KP DATA")
    print("=" * 60)
    
    # Check different possible KP tables
    kp_queries = [
        ("pipeline_kp_points", "SELECT COUNT(*), MIN(kp_value), MAX(kp_value) FROM pipeline_kp_points WHERE route_id = 4"),
        ("pipeline_kp_data", "SELECT COUNT(*), MIN(kp_value), MAX(kp_value) FROM pipeline_kp_data WHERE route_id = 4"),
        ("pipeline_sample_areas", "SELECT COUNT(*), MIN(kp_value), MAX(kp_value) FROM pipeline_sample_areas WHERE route_id = 4")
    ]
    
    found_kp_data = False
    
    for table_name, query in kp_queries:
        try:
            cursor.execute(query)
            result = cursor.fetchone()
            if result and result[0] > 0:
                count, min_kp, max_kp = result
                print(f"✅ {table_name} for Route 4:")
                print(f"   KP Points: {count}")
                print(f"   KP Range: {min_kp} to {max_kp}")
                found_kp_data = True
                
                # Show sample KP points
                cursor.execute(f"""
                    SELECT kp_value, 
                           CASE WHEN 'geom_wgs84' IN (SELECT column_name FROM information_schema.columns WHERE table_name = '{table_name}')
                                THEN ST_X(geom_wgs84) ELSE NULL END as longitude,
                           CASE WHEN 'geom_wgs84' IN (SELECT column_name FROM information_schema.columns WHERE table_name = '{table_name}')
                                THEN ST_Y(geom_wgs84) ELSE NULL END as latitude
                    FROM {table_name} 
                    WHERE route_id = 4 
                    ORDER BY kp_value 
                    LIMIT 5;
                """)
                
                sample_points = cursor.fetchall()
                print(f"   Sample KP Points:")
                for kp, lon, lat in sample_points:
                    coord_str = f" ({lon:.4f}, {lat:.4f})" if lon and lat else ""
                    print(f"     KP {kp}{coord_str}")
                    
        except Exception as e:
            print(f"❌ {table_name}: {e}")
    
    if not found_kp_data:
        print("❌ No KP data found for Route 4")
        
        # Check if there are any KP points for other routes
        try:
            cursor.execute("""
                SELECT route_id, COUNT(*) 
                FROM pipeline_kp_points 
                GROUP BY route_id 
                ORDER BY route_id;
            """)
            other_routes = cursor.fetchall()
            if other_routes:
                print(f"\n📋 KP data for other routes:")
                for route_id, count in other_routes:
                    print(f"   Route {route_id}: {count} KP points")
        except:
            pass
    
    cursor.close()
    conn.close()
    return found_kp_data

def check_project_4_routes():
    """Check all routes in project 4"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    print(f"\n📊 PROJECT 4 ROUTES")
    print("=" * 60)
    
    try:
        cursor.execute("""
            SELECT r.id, r.route_name, 
                   ST_Length(COALESCE(r.geom_albers, ST_Transform(r.geom, 3005))) / 1000.0 as length_km
            FROM pipeline_routes r
            WHERE r.project_id = 4
            ORDER BY r.id;
        """)
        
        routes = cursor.fetchall()
        if routes:
            print("✅ Routes in Project 4:")
            for route_id, route_name, length_km in routes:
                print(f"   Route {route_id}: {route_name} ({length_km:.2f} km)")
                
                # Check for KP points for each route
                try:
                    cursor.execute("SELECT COUNT(*) FROM pipeline_kp_points WHERE route_id = %s", (route_id,))
                    kp_count = cursor.fetchone()[0]
                    print(f"     KP Points: {kp_count}")
                except:
                    print(f"     KP Points: Unknown")
        else:
            print("❌ No routes found in Project 4")
            
    except Exception as e:
        print(f"❌ Error checking project routes: {e}")
    
    cursor.close()
    conn.close()

def main():
    print("🔍 CHECKING EXISTING KP SYSTEM")
    print("=" * 60)
    
    existing_tables = check_kp_tables()
    has_kp_data = check_route_4_kp_data()
    check_project_4_routes()
    
    print(f"\n💡 RECOMMENDATIONS:")
    print("=" * 60)
    
    if has_kp_data:
        print("✅ Found existing KP points - terrain function should use these!")
        print("✅ Update terrain function to sample at existing KP locations")
        print("✅ Link terrain data to existing KP point IDs")
    else:
        print("❌ No KP points found - need to generate KP points first")
        print("💡 Consider running KP generation before terrain sampling")
        print("💡 Or update terrain function to create KP points if missing")

if __name__ == "__main__":
    main()
