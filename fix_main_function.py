#!/usr/bin/env python3
"""
Fix the main generate_complete_sample_areas function
"""
import psycopg2
from dotenv import load_dotenv
import os

# Load environment variables
load_dotenv()

# Database configuration
DB_CONFIG = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'database': os.getenv('DB_NAME', 'genesis_llm_1_0'),
    'user': os.getenv('DB_USER', 'postgres'),
    'password': os.getenv('DB_PASSWORD', '')
}

def fix_main_function():
    """Fix the main generate_complete_sample_areas function"""
    
    main_function = """
CREATE OR REPLACE FUNCTION generate_complete_sample_areas(
    route_id_param INTEGER,
    kp_interval_meters NUMERIC DEFAULT 10.0
)
RETURNS TABLE(
    success BOOLEAN,
    kp_points_created INTEGER,
    sample_areas_created INTEGER,
    total_area_hectares NUMERIC,
    processing_time_seconds NUMERIC,
    summary_message TEXT
) AS $$
DECLARE
    step1_result RECORD;
    step2_result RECORD;
    step3_result RECORD;
    step4_result RECORD;
    step5_result RECORD;
    start_time TIMESTAMP;
    route_name VARCHAR;
BEGIN
    start_time := CURRENT_TIMESTAMP;
    
    -- Get route name for messaging
    SELECT COALESCE(r.route_name, 'Route ' || r.id) INTO route_name
    FROM pipeline_routes r WHERE r.id = route_id_param;
    
    -- Step 1: Generate KP Points
    SELECT * INTO step1_result FROM generate_kp_points(route_id_param, kp_interval_meters);
    
    -- Step 2: Create ROW Buffer
    SELECT * INTO step2_result FROM create_row_buffer(route_id_param);
    
    -- Step 3: Generate Voronoi Polygons
    SELECT * INTO step3_result FROM generate_voronoi_polygons(route_id_param);
    
    -- Step 4: Clip to ROW Boundary
    SELECT * INTO step4_result FROM clip_voronoi_to_row(route_id_param);
    
    -- Step 5: Complete and Update Progress
    SELECT * INTO step5_result FROM complete_sample_area_generation(route_id_param);
    
    -- Return comprehensive results (FIXED: removed problematic format)
    RETURN QUERY SELECT 
        TRUE,
        step1_result.points_created,
        step4_result.sample_areas_created,
        step4_result.total_area_hectares,
        step5_result.processing_time_seconds,
        'Sample area generation completed for ' || route_name || ': ' || 
        step1_result.points_created || ' KP points at ' || kp_interval_meters || 'm intervals, ' || 
        step4_result.sample_areas_created || ' sample areas covering ' || 
        ROUND(step4_result.total_area_hectares::numeric, 2) || ' hectares';
END;
$$ LANGUAGE plpgsql;
"""
    
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        conn.autocommit = True
        
        with conn.cursor() as cur:
            cur.execute(main_function)
            print("✅ Fixed main generate_complete_sample_areas function")
        
        conn.close()
        
    except Exception as e:
        print(f"❌ Error fixing main function: {e}")

if __name__ == '__main__':
    print("Fixing main function...")
    fix_main_function()
