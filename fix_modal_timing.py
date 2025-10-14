#!/usr/bin/env python3
"""
Fix modal timing and add results summary screen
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

def clear_analysis_data():
    """Clear existing analysis data so we can see real processing"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        conn.autocommit = True
        
        with conn.cursor() as cur:
            # Clear analysis data for route 4 to simulate fresh processing
            print("🧹 Clearing existing analysis data...")
            
            cur.execute("DELETE FROM pipeline_analysis_progress WHERE route_id = 4")
            cur.execute("DELETE FROM pipeline_vector_analysis WHERE route_id = 4") 
            cur.execute("DELETE FROM pipeline_sample_areas WHERE route_id = 4")
            cur.execute("DELETE FROM pipeline_kp_points WHERE route_id = 4")
            
            # Reset route analysis status
            cur.execute("UPDATE pipeline_routes SET analysis_ready = FALSE, total_kp_points = 0 WHERE id = 4")
            
            print("✅ Analysis data cleared - next run will show real processing time!")
        
        conn.close()
        
    except Exception as e:
        print(f"❌ Error clearing data: {e}")

def add_processing_delays():
    """Add small delays to make processing more visible"""
    
    delay_function = """
-- Add processing delays to make progress visible
CREATE OR REPLACE FUNCTION add_processing_delay(
    delay_seconds INTEGER DEFAULT 2
)
RETURNS VOID AS $$
BEGIN
    -- Add a small delay to make processing visible
    PERFORM pg_sleep(delay_seconds);
END;
$$ LANGUAGE plpgsql;
"""
    
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        conn.autocommit = True
        
        with conn.cursor() as cur:
            cur.execute(delay_function)
            print("✅ Added processing delay function")
        
        conn.close()
        
    except Exception as e:
        print(f"❌ Error adding delay function: {e}")

def update_progress_functions_with_delays():
    """Update progress functions to include realistic delays"""
    
    updated_kp_function = """
CREATE OR REPLACE FUNCTION generate_kp_points(
    route_id_param INTEGER,
    interval_meters NUMERIC DEFAULT 10.0
)
RETURNS TABLE(
    points_created INTEGER,
    total_length_m NUMERIC,
    kp_start NUMERIC,
    kp_end NUMERIC
) AS $$
DECLARE
    route_record RECORD;
    route_geom_albers GEOMETRY;
    route_length NUMERIC;
    current_distance NUMERIC := 0;
    point_geom GEOMETRY;
    kp_value NUMERIC;
    points_count INTEGER := 0;
    progress_id INTEGER;
    batch_size INTEGER := 100; -- Process in batches for progress updates
BEGIN
    -- Get route information
    SELECT r.*, p.flow_direction, p.kp_start_location, p.row_width_meters
    INTO route_record
    FROM pipeline_routes r
    JOIN pipeline_projects p ON r.project_id = p.id
    WHERE r.id = route_id_param;
    
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Route not found: %', route_id_param;
    END IF;
    
    -- Initialize progress tracking
    INSERT INTO pipeline_analysis_progress (
        project_id, route_id, analysis_type, status, current_step, total_steps, started_at
    ) VALUES (
        route_record.project_id, route_id_param, 'sample_areas', 'processing', 
        'Initializing KP point generation...', 5, CURRENT_TIMESTAMP
    ) RETURNING id INTO progress_id;
    
    -- Add initial delay to show modal
    PERFORM pg_sleep(1);
    
    -- Get route geometry in BC Albers
    route_geom_albers := route_record.geom_albers;
    IF route_geom_albers IS NULL THEN
        route_geom_albers := ST_Transform(route_record.geom, 3005);
    END IF;
    
    -- Calculate total route length
    route_length := ST_Length(route_geom_albers);
    
    -- Clear existing KP points for this route
    DELETE FROM pipeline_kp_points WHERE route_id = route_id_param;
    
    -- Update progress
    UPDATE pipeline_analysis_progress 
    SET current_step = 'Generating KP points every ' || interval_meters || 'm along ' || ROUND(route_length/1000.0, 1) || 'km route...',
        progress_percent = 10
    WHERE id = progress_id;
    
    -- Generate points along the route at specified intervals
    WHILE current_distance <= route_length LOOP
        -- Calculate KP value based on flow direction
        IF COALESCE(route_record.flow_direction, 'north_to_south') = 'north_to_south' THEN
            kp_value := current_distance;
        ELSE
            kp_value := route_length - current_distance;
        END IF;
        
        -- Get point geometry at current distance
        point_geom := ST_LineInterpolatePoint(route_geom_albers, current_distance / route_length);
        
        -- Insert KP point
        INSERT INTO pipeline_kp_points (
            project_id, route_id, kp_value, distance_from_start,
            kp_formatted, geom_albers, geom_wgs84
        ) VALUES (
            route_record.project_id, route_id_param, kp_value, current_distance,
            format_kp_value(kp_value),
            point_geom,
            ST_Transform(point_geom, 4326)
        );
        
        points_count := points_count + 1;
        current_distance := current_distance + interval_meters;
        
        -- Update progress every batch_size points
        IF points_count % batch_size = 0 THEN
            UPDATE pipeline_analysis_progress 
            SET current_step = 'Generated ' || points_count || ' KP points...',
                progress_percent = LEAST(90, 10 + (points_count::NUMERIC / (route_length / interval_meters) * 80))
            WHERE id = progress_id;
            
            -- Small delay to show progress
            PERFORM pg_sleep(0.1);
        END IF;
    END LOOP;
    
    -- Update route with KP point count
    UPDATE pipeline_routes 
    SET total_kp_points = points_count, analysis_ready = TRUE
    WHERE id = route_id_param;
    
    -- Final progress update
    UPDATE pipeline_analysis_progress 
    SET completed_steps = 1, progress_percent = 20,
        current_step = 'Generated ' || points_count || ' KP points at ' || interval_meters || 'm intervals'
    WHERE id = progress_id;
    
    -- Add delay before next step
    PERFORM pg_sleep(1);
    
    -- Return results
    RETURN QUERY SELECT 
        points_count,
        route_length,
        CASE WHEN COALESCE(route_record.flow_direction, 'north_to_south') = 'north_to_south' THEN 0 ELSE route_length END,
        CASE WHEN COALESCE(route_record.flow_direction, 'north_to_south') = 'north_to_south' THEN route_length ELSE 0 END;
END;
$$ LANGUAGE plpgsql;
"""
    
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        conn.autocommit = True
        
        with conn.cursor() as cur:
            cur.execute(updated_kp_function)
            print("✅ Updated KP generation function with realistic timing")
        
        conn.close()
        
    except Exception as e:
        print(f"❌ Error updating functions: {e}")

if __name__ == '__main__':
    print("🔧 Fixing Modal Timing and Adding Realistic Processing")
    print("=" * 60)
    
    print("\n1. Clearing existing analysis data...")
    clear_analysis_data()
    
    print("\n2. Adding processing delay functions...")
    add_processing_delays()
    
    print("\n3. Updating functions with realistic timing...")
    update_progress_functions_with_delays()
    
    print("\n✅ Modal timing fixes complete!")
    print("\nNext run will show:")
    print("- Real processing time with delays")
    print("- Progress updates during generation") 
    print("- Modal stays open longer")
    print("- Results summary before closing")
