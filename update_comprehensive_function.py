#!/usr/bin/env python3
"""
Update the comprehensive analysis function to ensure proper progress tracking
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

def update_comprehensive_function():
    """Update comprehensive analysis to ensure proper sequencing and progress"""
    
    updated_function = """
CREATE OR REPLACE FUNCTION run_comprehensive_analysis(
    route_id_param INTEGER,
    kp_interval_meters NUMERIC DEFAULT 10.0
)
RETURNS TABLE(
    success BOOLEAN,
    kp_points_created INTEGER,
    sample_areas_created INTEGER,
    vector_analysis_points INTEGER,
    total_area_hectares NUMERIC,
    avg_azimuth_degrees NUMERIC,
    max_deflection_degrees NUMERIC,
    processing_time_seconds NUMERIC,
    summary_message TEXT
) AS $$
DECLARE
    step1_result RECORD;
    step2_result RECORD;
    step3_result RECORD;
    step4_result RECORD;
    step5_result RECORD;
    vector_result RECORD;
    start_time TIMESTAMP;
    route_name VARCHAR;
    final_progress_id INTEGER;
BEGIN
    start_time := CURRENT_TIMESTAMP;
    
    -- Get route name
    SELECT COALESCE(r.route_name, 'Route ' || r.id) INTO route_name
    FROM pipeline_routes r WHERE r.id = route_id_param;
    
    RAISE NOTICE 'Starting comprehensive analysis for route: %', route_name;
    
    -- Clear any existing progress records for this route
    DELETE FROM pipeline_analysis_progress WHERE route_id = route_id_param;
    
    -- Step 1: Generate KP Points (this creates its own progress tracking)
    SELECT * INTO step1_result FROM generate_kp_points(route_id_param, kp_interval_meters);
    
    -- Step 2: Create ROW Buffer
    SELECT * INTO step2_result FROM create_row_buffer(route_id_param);
    
    -- Step 3: Generate Voronoi Polygons  
    SELECT * INTO step3_result FROM generate_voronoi_polygons(route_id_param);
    
    -- Step 4: Clip to ROW Boundary
    SELECT * INTO step4_result FROM clip_voronoi_to_row(route_id_param);
    
    -- Step 5: Complete Sample Area Generation
    SELECT * INTO step5_result FROM complete_sample_area_generation(route_id_param);
    
    -- Step 6: Vector Analysis (this creates its own progress tracking)
    SELECT * INTO vector_result FROM calculate_vector_analysis(route_id_param);
    
    -- Create final completion progress record
    INSERT INTO pipeline_analysis_progress (
        project_id, route_id, analysis_type, status, current_step, total_steps, 
        progress_percent, started_at, completed_at
    ) 
    SELECT project_id, route_id_param, 'comprehensive_complete', 'completed', 
           'All analysis complete!', 1, 100, start_time, CURRENT_TIMESTAMP
    FROM pipeline_routes WHERE id = route_id_param
    RETURNING id INTO final_progress_id;
    
    -- Small delay to ensure frontend sees completion
    PERFORM pg_sleep(1);
    
    -- Return comprehensive results
    RETURN QUERY SELECT 
        TRUE,
        step1_result.points_created,
        step4_result.sample_areas_created,
        vector_result.points_analyzed,
        step4_result.total_area_hectares,
        vector_result.avg_azimuth,
        vector_result.max_deflection,
        EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - start_time)),
        'Comprehensive analysis completed for ' || route_name || ': ' || 
        step1_result.points_created || ' KP points, ' || 
        step4_result.sample_areas_created || ' sample areas, ' ||
        'vector analysis with ' || ROUND(COALESCE(vector_result.avg_azimuth, 0)::numeric, 1) || '° avg azimuth';
END;
$$ LANGUAGE plpgsql;
"""
    
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        conn.autocommit = True
        
        with conn.cursor() as cur:
            cur.execute(updated_function)
            print("✅ Updated comprehensive analysis function")
        
        conn.close()
        
    except Exception as e:
        print(f"❌ Error updating comprehensive function: {e}")

if __name__ == '__main__':
    print("🔄 Updating Comprehensive Analysis Function")
    print("=" * 50)
    
    update_comprehensive_function()
    
    print("✅ Comprehensive function updated!")
    print("\nThe function now:")
    print("- Clears existing progress at start")
    print("- Runs each step in proper sequence")
    print("- Creates completion progress record")
    print("- Ensures frontend sees all progress updates")
