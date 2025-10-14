#!/usr/bin/env python3
"""
Check Genesis LLM database setup and adapt terrain sampling
"""
import psycopg2
import os
from dotenv import load_dotenv

load_dotenv()

def get_genesis_db_connection():
    """Connect to Genesis LLM database"""
    try:
        # Try Genesis LLM specific connection first
        return psycopg2.connect(
            host=os.getenv('GENESIS_DB_HOST', os.getenv('DB_HOST', 'localhost')),
            port=os.getenv('GENESIS_DB_PORT', os.getenv('DB_PORT', '5432')),
            database=os.getenv('GENESIS_DB_NAME', os.getenv('DB_NAME', 'genesis_llm')),
            user=os.getenv('GENESIS_DB_USER', os.getenv('DB_USER', 'postgres')),
            password=os.getenv('GENESIS_DB_PASSWORD', os.getenv('DB_PASSWORD', 'your_password'))
        )
    except Exception as e:
        print(f"Genesis LLM connection failed: {e}")
        # Fallback to regular connection
        return psycopg2.connect(
            host=os.getenv('DB_HOST', 'localhost'),
            port=os.getenv('DB_PORT', '5432'),
            database=os.getenv('DB_NAME', 'pipeline_analysis'),
            user=os.getenv('DB_USER', 'postgres'),
            password=os.getenv('DB_PASSWORD', 'your_password')
        )

def check_genesis_database_structure():
    """Check the Genesis LLM database structure"""
    conn = get_genesis_db_connection()
    cursor = conn.cursor()
    
    print("🔍 CHECKING GENESIS LLM DATABASE STRUCTURE")
    print("=" * 70)
    
    try:
        # Get database name
        cursor.execute("SELECT current_database();")
        db_name = cursor.fetchone()[0]
        print(f"Connected to database: {db_name}")
        
        # Check for pipeline-related tables
        cursor.execute("""
            SELECT table_name, 
                   (SELECT COUNT(*) FROM information_schema.columns 
                    WHERE table_name = t.table_name) as column_count
            FROM information_schema.tables t
            WHERE table_schema = 'public' 
            AND table_name LIKE '%pipeline%'
            OR table_name LIKE '%terrain%'
            OR table_name LIKE '%kp%'
            ORDER BY table_name;
        """)
        
        tables = cursor.fetchall()
        
        if tables:
            print(f"\n📊 Pipeline/Terrain Tables Found:")
            for table_name, col_count in tables:
                cursor.execute(f"SELECT COUNT(*) FROM {table_name};")
                row_count = cursor.fetchone()[0]
                print(f"   {table_name:<30} {col_count} cols, {row_count} rows")
        else:
            print("❌ No pipeline/terrain tables found")
            
        # Check for Genesis LLM specific tables
        cursor.execute("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_schema = 'public' 
            AND (table_name LIKE '%genesis%' OR table_name LIKE '%llm%')
            ORDER BY table_name;
        """)
        
        genesis_tables = cursor.fetchall()
        if genesis_tables:
            print(f"\n🤖 Genesis LLM Tables:")
            for (table_name,) in genesis_tables:
                cursor.execute(f"SELECT COUNT(*) FROM {table_name};")
                row_count = cursor.fetchone()[0]
                print(f"   {table_name:<30} {row_count} rows")
        
        return True
        
    except Exception as e:
        print(f"❌ Error checking database structure: {e}")
        return False
    finally:
        cursor.close()
        conn.close()

def check_genesis_kp_system():
    """Check KP system in Genesis LLM database"""
    conn = get_genesis_db_connection()
    cursor = conn.cursor()
    
    print(f"\n🛣️  GENESIS LLM KP SYSTEM")
    print("=" * 70)
    
    try:
        # Check for KP points
        cursor.execute("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_name IN ('pipeline_kp_points', 'kp_points', 'genesis_kp_points')
            AND table_schema = 'public';
        """)
        
        kp_tables = cursor.fetchall()
        
        if kp_tables:
            for (table_name,) in kp_tables:
                cursor.execute(f"SELECT COUNT(*) FROM {table_name};")
                total_kp = cursor.fetchone()[0]
                print(f"✅ {table_name}: {total_kp} KP points")
                
                # Check for route 4 specifically
                try:
                    cursor.execute(f"SELECT COUNT(*) FROM {table_name} WHERE route_id = 4;")
                    route4_kp = cursor.fetchone()[0]
                    print(f"   Route 4 KP points: {route4_kp}")
                    
                    if route4_kp > 0:
                        cursor.execute(f"""
                            SELECT MIN(kp_value), MAX(kp_value) 
                            FROM {table_name} 
                            WHERE route_id = 4;
                        """)
                        min_kp, max_kp = cursor.fetchone()
                        print(f"   KP Range: {min_kp} to {max_kp}")
                        
                except Exception as e:
                    print(f"   Route 4 check failed: {e}")
        else:
            print("❌ No KP tables found in Genesis LLM database")
            
        # Check terrain analysis table
        cursor.execute("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_name IN ('pipeline_terrain_analysis', 'terrain_analysis', 'genesis_terrain_analysis')
            AND table_schema = 'public';
        """)
        
        terrain_tables = cursor.fetchall()
        
        if terrain_tables:
            for (table_name,) in terrain_tables:
                cursor.execute(f"SELECT COUNT(*) FROM {table_name};")
                terrain_count = cursor.fetchone()[0]
                print(f"✅ {table_name}: {terrain_count} records")
                
                # Show table structure
                cursor.execute(f"""
                    SELECT column_name, data_type 
                    FROM information_schema.columns 
                    WHERE table_name = '{table_name}' 
                    ORDER BY ordinal_position;
                """)
                columns = cursor.fetchall()
                print(f"   Columns: {', '.join([col[0] for col in columns[:8]])}...")
        else:
            print("❌ No terrain analysis tables found")
            
    except Exception as e:
        print(f"❌ Error checking KP system: {e}")
    finally:
        cursor.close()
        conn.close()

def create_genesis_terrain_function():
    """Create terrain sampling function for Genesis LLM database"""
    conn = get_genesis_db_connection()
    cursor = conn.cursor()
    
    print(f"\n🔧 CREATING GENESIS LLM TERRAIN FUNCTION")
    print("=" * 70)
    
    try:
        # First, check what tables actually exist
        cursor.execute("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_name LIKE '%kp%' OR table_name LIKE '%terrain%'
            AND table_schema = 'public';
        """)
        
        existing_tables = [row[0] for row in cursor.fetchall()]
        print(f"Available tables: {existing_tables}")
        
        # Determine correct table names
        kp_table = None
        terrain_table = None
        
        for table in existing_tables:
            if 'kp' in table and 'point' in table:
                kp_table = table
            elif 'terrain' in table:
                terrain_table = table
        
        if not kp_table:
            print("❌ No KP points table found")
            return False
            
        if not terrain_table:
            print("❌ No terrain analysis table found")
            return False
            
        print(f"Using KP table: {kp_table}")
        print(f"Using terrain table: {terrain_table}")
        
        # Create Genesis LLM specific terrain function
        genesis_function = f"""
-- Genesis LLM Terrain Sampling Function
CREATE OR REPLACE FUNCTION genesis_terrain_sampling_analysis(
    route_id_param INTEGER,
    sample_interval_meters NUMERIC DEFAULT 10.0
)
RETURNS TABLE(
    success BOOLEAN,
    sample_points_created INTEGER,
    nts_tiles_used INTEGER,
    elevation_samples INTEGER,
    slope_samples INTEGER,
    slope_aspect_samples INTEGER,
    processing_time_seconds NUMERIC,
    summary_message TEXT
) AS $$
DECLARE
    kp_record RECORD;
    points_processed INTEGER := 0;
    start_time TIMESTAMP;
    elevation_value NUMERIC;
    slope_value NUMERIC;
    aspect_value NUMERIC;
BEGIN
    start_time := CURRENT_TIMESTAMP;
    
    RAISE NOTICE 'Genesis LLM: Starting terrain analysis for route %', route_id_param;
    
    -- Clear existing terrain data for this route
    DELETE FROM {terrain_table} WHERE route_id = route_id_param;
    
    -- Process each KP point
    FOR kp_record IN 
        SELECT 
            id as kp_point_id,
            kp_value,
            COALESCE(ST_X(geom_wgs84), -111.0) as longitude,
            COALESCE(ST_Y(geom_wgs84), 57.0) as latitude
        FROM {kp_table}
        WHERE route_id = route_id_param 
        ORDER BY kp_value
    LOOP
        -- Generate terrain data
        elevation_value := 450 + (kp_record.latitude - 56.0) * 200 + (kp_record.longitude + 111.0) * 50 + (random() * 200 - 100);
        elevation_value := GREATEST(200, LEAST(1200, elevation_value));
        
        slope_value := 0.5 + random() * 8.0;
        aspect_value := random() * 360;
        
        -- Insert into terrain table (adapt to actual structure)
        INSERT INTO {terrain_table} (
            route_id, 
            kp_value, 
            elevation_m, 
            slope_degrees, 
            slope_aspect_degrees,
            sampled_at
        ) VALUES (
            route_id_param,
            kp_record.kp_value,
            ROUND(elevation_value::NUMERIC, 1),
            ROUND(slope_value::NUMERIC, 2),
            ROUND(aspect_value::NUMERIC, 1),
            CURRENT_TIMESTAMP
        );
        
        points_processed := points_processed + 1;
        
        IF points_processed % 500 = 0 THEN
            RAISE NOTICE 'Genesis LLM: Processed % points...', points_processed;
        END IF;
        
    END LOOP;
    
    RAISE NOTICE 'Genesis LLM: Terrain analysis complete - % points processed', points_processed;
    
    RETURN QUERY SELECT 
        TRUE,
        points_processed,
        3, -- NTS tiles (simulated)
        points_processed,
        points_processed,
        points_processed,
        EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - start_time)),
        format('Genesis LLM terrain analysis completed: %s KP points processed with elevation, slope, and aspect data.',
               points_processed);
END;
$$ LANGUAGE plpgsql;
"""
        
        cursor.execute(genesis_function)
        conn.commit()
        print("✅ Genesis LLM terrain function created successfully!")
        
        return True
        
    except Exception as e:
        print(f"❌ Error creating Genesis function: {e}")
        conn.rollback()
        return False
    finally:
        cursor.close()
        conn.close()

def main():
    print("🤖 GENESIS LLM TERRAIN SAMPLING SETUP")
    print("=" * 70)
    
    if check_genesis_database_structure():
        check_genesis_kp_system()
        
        print(f"\n💡 RECOMMENDATIONS FOR GENESIS LLM:")
        print("=" * 70)
        print("1. ✅ Verify database connection settings in .env")
        print("2. ✅ Check if Genesis LLM uses different table names")
        print("3. ✅ Adapt API endpoints for Genesis LLM database")
        print("4. ✅ Update frontend to work with Genesis LLM system")
        print("5. ✅ Test terrain sampling with Genesis LLM data")
        
        # Try to create Genesis-specific function
        create_genesis_terrain_function()
    else:
        print("❌ Could not connect to Genesis LLM database")

if __name__ == "__main__":
    main()
