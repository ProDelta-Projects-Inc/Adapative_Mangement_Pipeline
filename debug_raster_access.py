#!/usr/bin/env python3
"""
Debug raster file access and sampling issues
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

def test_raster_file_access():
    """Test if PostgreSQL can access the raster files"""
    conn = get_db_connection()
    if not conn:
        return
    
    try:
        cursor = conn.cursor()
        
        # Test elevation file access
        elevation_file = 'D:/Windsurf_Projects/Dasbhaord IDEA/Data_Catelogue/Alberta/Rasters/Elevation/073L_Elevation.tif'
        
        print("🔍 Testing raster file access...")
        print(f"File path: {elevation_file}")
        
        # Check if file exists from Python perspective
        if os.path.exists(elevation_file):
            print("✅ File exists (Python check)")
            size_mb = os.path.getsize(elevation_file) / (1024*1024)
            print(f"   File size: {size_mb:.1f} MB")
        else:
            print("❌ File does not exist (Python check)")
            return
        
        # Test PostgreSQL GDAL access
        print("\n🧪 Testing PostgreSQL GDAL access...")
        
        try:
            # Test 1: Can PostgreSQL load the raster?
            cursor.execute("SELECT ST_FromGDALRaster(%s) IS NOT NULL as can_load;", (elevation_file,))
            can_load = cursor.fetchone()[0]
            
            if can_load:
                print("✅ PostgreSQL can load raster with ST_FromGDALRaster")
                
                # Test 2: Get raster metadata
                cursor.execute("""
                    SELECT 
                        ST_Width(ST_FromGDALRaster(%s)) as width,
                        ST_Height(ST_FromGDALRaster(%s)) as height,
                        ST_SRID(ST_FromGDALRaster(%s)) as srid,
                        ST_UpperLeftX(ST_FromGDALRaster(%s)) as upper_left_x,
                        ST_UpperLeftY(ST_FromGDALRaster(%s)) as upper_left_y;
                """, (elevation_file, elevation_file, elevation_file, elevation_file, elevation_file))
                
                metadata = cursor.fetchone()
                if metadata:
                    width, height, srid, ulx, uly = metadata
                    print(f"   Raster dimensions: {width} x {height}")
                    print(f"   Coordinate system: EPSG:{srid}")
                    print(f"   Upper left corner: ({ulx}, {uly})")
                else:
                    print("⚠️  Could not get raster metadata")
                    
            else:
                print("❌ PostgreSQL cannot load raster with ST_FromGDALRaster")
                
        except Exception as e:
            print(f"❌ PostgreSQL GDAL error: {e}")
        
        cursor.close()
        conn.close()
        
    except Exception as e:
        print(f"❌ Error testing raster access: {e}")

def test_coordinate_sampling():
    """Test sampling at specific coordinates"""
    conn = get_db_connection()
    if not conn:
        return
    
    try:
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        
        print("\n🎯 Testing coordinate sampling...")
        
        # Get a sample KP point with transformed coordinates
        cursor.execute("""
            SELECT 
                kp_value,
                ST_X(geom_wgs84) as longitude,
                ST_Y(geom_wgs84) as latitude,
                ST_X(ST_Transform(geom_albers, 3156)) as utm_x,
                ST_Y(ST_Transform(geom_albers, 3156)) as utm_y,
                ST_Transform(geom_albers, 3156) as geom_utm
            FROM pipeline_kp_points 
            WHERE route_id = 4 
            ORDER BY kp_value 
            LIMIT 1;
        """)
        
        kp_point = cursor.fetchone()
        if not kp_point:
            print("❌ No KP point found")
            return
        
        print(f"Testing KP {kp_point['kp_value']}:")
        print(f"  WGS84: ({kp_point['longitude']:.6f}, {kp_point['latitude']:.6f})")
        print(f"  UTM Zone 9N: ({kp_point['utm_x']:.2f}, {kp_point['utm_y']:.2f})")
        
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
            print(f"  NTS Tile: {nts_tile}")
            
            elevation_file = f'D:/Windsurf_Projects/Dasbhaord IDEA/Data_Catelogue/Alberta/Rasters/Elevation/{nts_tile}_Elevation.tif'
            
            # Test sampling with different approaches
            print("\n🧪 Testing different sampling approaches...")
            
            # Approach 1: Direct UTM coordinates
            try:
                cursor.execute("""
                    SELECT ST_Value(
                        ST_FromGDALRaster(%s),
                        %s
                    ) as elevation_value;
                """, (elevation_file, kp_point['geom_utm']))
                
                result = cursor.fetchone()
                if result and result['elevation_value'] is not None:
                    print(f"✅ Approach 1 (UTM): {result['elevation_value']}")
                else:
                    print("❌ Approach 1 (UTM): NULL")
                    
            except Exception as e:
                print(f"❌ Approach 1 error: {e}")
            
            # Approach 2: Create point from UTM coordinates
            try:
                cursor.execute("""
                    SELECT ST_Value(
                        ST_FromGDALRaster(%s),
                        ST_SetSRID(ST_MakePoint(%s, %s), 3156)
                    ) as elevation_value;
                """, (elevation_file, kp_point['utm_x'], kp_point['utm_y']))
                
                result = cursor.fetchone()
                if result and result['elevation_value'] is not None:
                    print(f"✅ Approach 2 (MakePoint): {result['elevation_value']}")
                else:
                    print("❌ Approach 2 (MakePoint): NULL")
                    
            except Exception as e:
                print(f"❌ Approach 2 error: {e}")
            
            # Approach 3: Transform WGS84 to raster CRS
            try:
                cursor.execute("""
                    SELECT ST_Value(
                        ST_FromGDALRaster(%s),
                        ST_Transform(ST_SetSRID(ST_MakePoint(%s, %s), 4326), 3156)
                    ) as elevation_value;
                """, (elevation_file, kp_point['longitude'], kp_point['latitude']))
                
                result = cursor.fetchone()
                if result and result['elevation_value'] is not NULL:
                    print(f"✅ Approach 3 (WGS84→UTM): {result['elevation_value']}")
                else:
                    print("❌ Approach 3 (WGS84→UTM): NULL")
                    
            except Exception as e:
                print(f"❌ Approach 3 error: {e}")
        else:
            print(f"⚠️  Point outside NTS tile boundaries")
        
        cursor.close()
        conn.close()
        
    except Exception as e:
        print(f"❌ Error testing coordinate sampling: {e}")

def check_gdal_drivers():
    """Check available GDAL drivers in PostgreSQL"""
    conn = get_db_connection()
    if not conn:
        return
    
    try:
        cursor = conn.cursor()
        
        print("\n🔧 Checking GDAL configuration...")
        
        # Check if GDAL functions are available
        try:
            cursor.execute("SELECT postgis_gdal_version();")
            gdal_version = cursor.fetchone()[0]
            print(f"✅ PostGIS GDAL version: {gdal_version}")
        except Exception as e:
            print(f"❌ PostGIS GDAL not available: {e}")
            return
        
        # Check raster support
        try:
            cursor.execute("SELECT postgis_raster_lib_version();")
            raster_version = cursor.fetchone()[0]
            print(f"✅ PostGIS Raster version: {raster_version}")
        except Exception as e:
            print(f"❌ PostGIS Raster not available: {e}")
        
        cursor.close()
        conn.close()
        
    except Exception as e:
        print(f"❌ Error checking GDAL: {e}")

def main():
    """Run all diagnostic tests"""
    print("🔍 RASTER SAMPLING DIAGNOSTIC - DETAILED")
    print("=" * 60)
    
    # 1. Check GDAL availability
    check_gdal_drivers()
    
    # 2. Test raster file access
    test_raster_file_access()
    
    # 3. Test coordinate sampling
    test_coordinate_sampling()
    
    print("\n" + "=" * 60)
    print("🎯 DIAGNOSIS COMPLETE")
    print("If all tests show NULL values, the issue is likely:")
    print("1. Raster coordinate system mismatch")
    print("2. Point falls outside raster extent")
    print("3. GDAL driver configuration issue")
    print("4. File permission/access problem")

if __name__ == "__main__":
    main()
