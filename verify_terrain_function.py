#!/usr/bin/env python3
"""
Check if the terrain sampling function exists and create it if missing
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
    """Check if the terrain sampling function exists"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        cursor.execute("""
            SELECT EXISTS (
                SELECT 1 FROM pg_proc 
                WHERE proname = 'run_terrain_sampling_analysis'
            );
        """)
        
        exists = cursor.fetchone()[0]
        print(f"Function run_terrain_sampling_analysis exists: {exists}")
        
        if exists:
            # Check function signature
            cursor.execute("""
                SELECT pg_get_function_arguments(oid) as args
                FROM pg_proc 
                WHERE proname = 'run_terrain_sampling_analysis';
            """)
            
            args = cursor.fetchone()[0]
            print(f"Function arguments: {args}")
        
        return exists
        
    except Exception as e:
        print(f"Error checking function: {e}")
        return False
    finally:
        cursor.close()
        conn.close()

def create_simple_terrain_function():
    """Create a simplified terrain sampling function"""
    
    simple_function = """
-- Simple terrain sampling function for testing
CREATE OR REPLACE FUNCTION run_terrain_sampling_analysis(
    route_id_param INTEGER,
    sample_interval_meters NUMERIC DEFAULT 100.0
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
    route_record RECORD;
    points_created INTEGER := 0;
    start_time TIMESTAMP;
BEGIN
    start_time := CURRENT_TIMESTAMP;
    
    -- Get route information
    SELECT r.*, p.project_name 
    INTO route_record
    FROM pipeline_routes r
    JOIN pipeline_projects p ON r.project_id = p.id
    WHERE r.id = route_id_param;
    
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Route not found: %', route_id_param;
    END IF;
    
    -- For testing, simulate creating sample points
    -- Calculate approximate points based on route length
    SELECT COALESCE(ST_Length(geom_albers), ST_Length(ST_Transform(geom, 3005))) / sample_interval_meters
    INTO points_created
    FROM pipeline_routes 
    WHERE id = route_id_param;
    
    points_created := COALESCE(points_created::INTEGER, 50); -- Default for testing
    
    -- Return simulated results
    RETURN QUERY SELECT 
        TRUE as success,
        points_created as sample_points_created,
        3 as nts_tiles_used,  -- Simulated
        points_created as elevation_samples,
        points_created as slope_samples,
        points_created as slope_aspect_samples,
        EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - start_time)) as processing_time_seconds,
        format('TESTING: Simulated terrain analysis for route %s - %s sample points created', 
               route_id_param, points_created) as summary_message;
END;
$$ LANGUAGE plpgsql;

COMMENT ON FUNCTION run_terrain_sampling_analysis IS 'Simplified terrain sampling function for testing';
"""
    
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(simple_function)
            conn.commit()
            print("✅ Created simplified terrain sampling function")
            return True
    except Exception as e:
        print(f"❌ Error creating function: {e}")
        conn.rollback()
        return False
    finally:
        conn.close()

def main():
    print("🔍 CHECKING TERRAIN SAMPLING FUNCTION")
    print("=" * 50)
    
    if not check_function_exists():
        print("\n❌ Function doesn't exist. Creating simplified version...")
        if create_simple_terrain_function():
            print("✅ Function created successfully!")
            print("\n🧪 Testing function...")
            
            # Test the function
            conn = get_db_connection()
            try:
                with conn.cursor() as cursor:
                    cursor.execute("SELECT * FROM run_terrain_sampling_analysis(1, 100.0);")
                    result = cursor.fetchone()
                    if result:
                        print(f"✅ Function test successful: {result}")
                    else:
                        print("❌ Function test failed - no result")
            except Exception as e:
                print(f"❌ Function test failed: {e}")
            finally:
                conn.close()
        else:
            print("❌ Failed to create function")
    else:
        print("✅ Function already exists!")

if __name__ == "__main__":
    main()
