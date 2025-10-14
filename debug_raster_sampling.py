#!/usr/bin/env python3
"""
Debug script to troubleshoot raster sampling issues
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

def check_function_exists():
    """Check if the comprehensive function exists"""
    conn = get_db_connection()
    if not conn:
        return False
    
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT EXISTS(
                SELECT 1 FROM pg_proc 
                WHERE proname = 'genesis_terrain_sampling_analysis'
            );
        """)
        exists = cursor.fetchone()[0]
        
        if exists:
            print("✅ Function 'genesis_terrain_sampling_analysis' exists")
        else:
            print("❌ Function 'genesis_terrain_sampling_analysis' NOT found")
            print("   → You need to run: \\i comprehensive_raster_sampling.sql")
        
        cursor.close()
        conn.close()
        return exists
    except Exception as e:
        print(f"❌ Error checking function: {e}")
        return False

def check_kp_points(route_id=4):
    """Check if KP points exist for the route"""
    conn = get_db_connection()
    if not conn:
        return False
    
    try:
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        
        # Check KP points
        cursor.execute("SELECT COUNT(*) FROM pipeline_kp_points WHERE route_id = %s;", (route_id,))
        kp_count = cursor.fetchone()[0]
        
        if kp_count > 0:
            print(f"✅ Found {kp_count} KP points for route {route_id}")
            
            # Get sample coordinates
            cursor.execute("""
                SELECT 
                    kp_value,
                    ST_X(geom_wgs84) as longitude,
                    ST_Y(geom_wgs84) as latitude,
                    ST_SRID(geom_albers) as srid_albers
                FROM pipeline_kp_points 
                WHERE route_id = %s 
                ORDER BY kp_value 
                LIMIT 3;
            """, (route_id,))
            
            points = cursor.fetchall()
            print("   Sample KP points:")
            for point in points:
                print(f"     KP {point['kp_value']}: ({point['longitude']:.6f}, {point['latitude']:.6f}) SRID: {point['srid_albers']}")
        else:
            print(f"❌ No KP points found for route {route_id}")
            print("   → You need to generate KP points first")
        
        cursor.close()
        conn.close()
        return kp_count > 0
    except Exception as e:
        print(f"❌ Error checking KP points: {e}")
        return False

def check_raster_files():
    """Check if raster files exist and are accessible"""
    base_path = r'D:\Windsurf_Projects\Dasbhaord IDEA\Data_Catelogue\Alberta\Rasters'
    
    print(f"🔍 Checking raster files in: {base_path}")
    
    # Check elevation files (we know these exist)
    elevation_path = os.path.join(base_path, 'Elevation')
    if os.path.exists(elevation_path):
        files = [f for f in os.listdir(elevation_path) if f.endswith('.tif')]
        print(f"✅ Elevation directory exists with {len(files)} .tif files:")
        for file in files[:3]:  # Show first 3
            file_path = os.path.join(elevation_path, file)
            size_mb = os.path.getsize(file_path) / (1024*1024)
            print(f"     {file} ({size_mb:.1f} MB)")
    else:
        print(f"❌ Elevation directory not found: {elevation_path}")
    
    # Check if PostgreSQL can access the files
    print(f"\n🔍 Testing PostgreSQL file access...")
    conn = get_db_connection()
    if conn:
        try:
            cursor = conn.cursor()
            test_file = os.path.join(elevation_path, '073L_Elevation.tif')
            if os.path.exists(test_file):
                # Try to load raster metadata
                cursor.execute("SELECT ST_BandMetaData(ST_FromGDALRaster(%s), 1);", (test_file,))
                metadata = cursor.fetchone()
                if metadata:
                    print(f"✅ PostgreSQL can access raster file: {test_file}")
                else:
                    print(f"❌ PostgreSQL cannot read raster metadata from: {test_file}")
            else:
                print(f"❌ Test file not found: {test_file}")
            
            cursor.close()
            conn.close()
        except Exception as e:
            print(f"❌ PostgreSQL raster access error: {e}")

def check_analysis_results(route_id=4):
    """Check what's in the analysis tables"""
    conn = get_db_connection()
    if not conn:
        return
    
    try:
        cursor = conn.cursor()
        
        # Check terrain analysis
        cursor.execute("SELECT COUNT(*) FROM pipeline_terrain_analysis WHERE route_id = %s;", (route_id,))
        terrain_count = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM pipeline_terrain_analysis WHERE route_id = %s AND elevation_m IS NOT NULL;", (route_id,))
        elevation_samples = cursor.fetchone()[0]
        
        print(f"\n📊 Analysis Results for Route {route_id}:")
        print(f"   Terrain records: {terrain_count}")
        print(f"   Elevation samples: {elevation_samples}")
        
        if terrain_count > 0:
            # Get sample data
            cursor.execute("""
                SELECT kp_value, elevation_m, slope_degrees, slope_aspect_degrees
                FROM pipeline_terrain_analysis 
                WHERE route_id = %s 
                ORDER BY kp_value 
                LIMIT 3;
            """, (route_id,))
            
            samples = cursor.fetchall()
            print("   Sample data:")
            for sample in samples:
                kp, elev, slope, aspect = sample
                print(f"     KP {kp}: Elev={elev}, Slope={slope}, Aspect={aspect}")
        
        cursor.close()
        conn.close()
    except Exception as e:
        print(f"❌ Error checking analysis results: {e}")

def check_coordinate_systems():
    """Check coordinate system compatibility"""
    conn = get_db_connection()
    if not conn:
        return
    
    try:
        cursor = conn.cursor()
        
        # Check KP points coordinate system
        cursor.execute("""
            SELECT DISTINCT ST_SRID(geom_albers) as srid_albers, ST_SRID(geom_wgs84) as srid_wgs84
            FROM pipeline_kp_points 
            LIMIT 1;
        """)
        
        result = cursor.fetchone()
        if result:
            srid_albers, srid_wgs84 = result
            print(f"\n🗺️  Coordinate Systems:")
            print(f"   KP Points Albers SRID: {srid_albers}")
            print(f"   KP Points WGS84 SRID: {srid_wgs84}")
            
            if srid_albers == 3156:
                print("✅ Albers coordinate system is correct (EPSG:3156)")
            else:
                print(f"⚠️  Albers SRID {srid_albers} may not match raster coordinate system")
        
        cursor.close()
        conn.close()
    except Exception as e:
        print(f"❌ Error checking coordinate systems: {e}")

def run_test_sampling(route_id=4):
    """Try to run a single point test sampling"""
    conn = get_db_connection()
    if not conn:
        return
    
    try:
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        
        print(f"\n🧪 Testing single point sampling...")
        
        # Get one KP point
        cursor.execute("""
            SELECT 
                id, kp_value, 
                ST_X(geom_wgs84) as longitude,
                ST_Y(geom_wgs84) as latitude,
                geom_albers
            FROM pipeline_kp_points 
            WHERE route_id = %s 
            ORDER BY kp_value 
            LIMIT 1;
        """, (route_id,))
        
        kp_point = cursor.fetchone()
        if not kp_point:
            print("❌ No KP point found for testing")
            return
        
        print(f"   Testing KP {kp_point['kp_value']} at ({kp_point['longitude']:.6f}, {kp_point['latitude']:.6f})")
        
        # Determine NTS tile
        longitude = kp_point['longitude']
        latitude = kp_point['latitude']
        
        nts_tile = None
        if -114.5 <= longitude <= -113 and 51.5 <= latitude <= 52:
            nts_tile = '073L'
        elif -113 <= longitude <= -111.5 and 51.5 <= latitude <= 52:
            nts_tile = '073M'
        elif -117.5 <= longitude <= -116 and 52 <= latitude <= 52.5:
            nts_tile = '074D'
        elif -116 <= longitude <= -114.5 and 52 <= latitude <= 52.5:
            nts_tile = '074E'
        
        if nts_tile:
            print(f"   Determined NTS tile: {nts_tile}")
            
            # Test file path
            elevation_file = f"D:\\Windsurf_Projects\\Dasbhaord IDEA\\Data_Catelogue\\Alberta\\Rasters\\Elevation\\{nts_tile}_Elevation.tif"
            
            if os.path.exists(elevation_file):
                print(f"✅ Elevation file exists: {elevation_file}")
                
                # Try to sample
                try:
                    cursor.execute("""
                        SELECT ST_Value(
                            ST_FromGDALRaster(%s),
                            %s
                        ) as elevation_value;
                    """, (elevation_file, kp_point['geom_albers']))
                    
                    result = cursor.fetchone()
                    if result and result['elevation_value'] is not None:
                        print(f"✅ Successfully sampled elevation: {result['elevation_value']}")
                    else:
                        print(f"⚠️  Sampling returned NULL - point may be outside raster extent")
                        
                except Exception as e:
                    print(f"❌ Sampling error: {e}")
            else:
                print(f"❌ Elevation file not found: {elevation_file}")
        else:
            print(f"⚠️  Point coordinates don't match any NTS tile boundaries")
        
        cursor.close()
        conn.close()
    except Exception as e:
        print(f"❌ Error in test sampling: {e}")

def main():
    """Run all diagnostic checks"""
    print("🔍 RASTER SAMPLING DIAGNOSTIC")
    print("=" * 50)
    
    # 1. Check if function exists
    print("\n1. Checking function deployment...")
    function_exists = check_function_exists()
    
    # 2. Check KP points
    print("\n2. Checking KP points...")
    kp_exists = check_kp_points()
    
    # 3. Check raster files
    print("\n3. Checking raster files...")
    check_raster_files()
    
    # 4. Check coordinate systems
    check_coordinate_systems()
    
    # 5. Check analysis results
    check_analysis_results()
    
    # 6. Test sampling if everything looks good
    if function_exists and kp_exists:
        run_test_sampling()
    
    print("\n" + "=" * 50)
    print("🎯 NEXT STEPS:")
    if not function_exists:
        print("   1. Deploy function: \\i comprehensive_raster_sampling.sql")
    if not kp_exists:
        print("   2. Generate KP points for your route")
    print("   3. Check coordinate system alignment")
    print("   4. Verify raster file accessibility")

if __name__ == "__main__":
    main()
