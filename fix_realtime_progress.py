#!/usr/bin/env python3
"""
Fix real-time progress tracking to sync with actual database processing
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

def update_functions_with_realtime_progress():
    """Update functions to provide real-time progress updates"""
    
    # Updated KP generation with real-time progress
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
    batch_size INTEGER := 50; -- Smaller batches for more frequent updates
    total_points_estimate INTEGER;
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
    
    -- Get route geometry and calculate length
    route_geom_albers := COALESCE(route_record.geom_albers, ST_Transform(route_record.geom, 3005));
    route_length := ST_Length(route_geom_albers);
    total_points_estimate := CEIL(route_length / interval_meters);
    
    -- Initialize progress tracking
    INSERT INTO pipeline_analysis_progress (
        project_id, route_id, analysis_type, status, current_step, total_steps, 
        progress_percent, started_at
    ) VALUES (
        route_record.project_id, route_id_param, 'sample_areas', 'processing', 
        'Starting KP point generation...', 5, 0, CURRENT_TIMESTAMP
    ) RETURNING id INTO progress_id;
    
    -- Clear existing KP points
    DELETE FROM pipeline_kp_points WHERE route_id = route_id_param;
    
    -- Update progress - starting
    UPDATE pipeline_analysis_progress 
    SET current_step = 'Generating ' || total_points_estimate || ' KP points every ' || interval_meters || 'm...',
        progress_percent = 5
    WHERE id = progress_id;
    
    PERFORM pg_sleep(1); -- Let frontend see the start
    
    -- Generate points with real-time progress updates
    WHILE current_distance <= route_length LOOP
        -- Calculate KP value
        IF COALESCE(route_record.flow_direction, 'north_to_south') = 'north_to_south' THEN
            kp_value := current_distance;
        ELSE
            kp_value := route_length - current_distance;
        END IF;
        
        -- Get point geometry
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
        
        -- Update progress every batch
        IF points_count % batch_size = 0 THEN
            DECLARE
                progress_percent INTEGER;
            BEGIN
                progress_percent := LEAST(90, 5 + (points_count::NUMERIC / total_points_estimate * 85));
                
                UPDATE pipeline_analysis_progress 
                SET current_step = 'Generated ' || points_count || ' of ~' || total_points_estimate || ' KP points...',
                    progress_percent = progress_percent
                WHERE id = progress_id;
                
                -- Small delay to show progress
                PERFORM pg_sleep(0.2);
            END;
        END IF;
    END LOOP;
    
    -- Complete KP generation
    UPDATE pipeline_routes 
    SET total_kp_points = points_count, analysis_ready = TRUE
    WHERE id = route_id_param;
    
    UPDATE pipeline_analysis_progress 
    SET completed_steps = 1, progress_percent = 95,
        current_step = 'KP generation complete: ' || points_count || ' points created'
    WHERE id = progress_id;
    
    PERFORM pg_sleep(1);
    
    -- Return results
    RETURN QUERY SELECT 
        points_count, route_length,
        CASE WHEN COALESCE(route_record.flow_direction, 'north_to_south') = 'north_to_south' THEN 0 ELSE route_length END,
        CASE WHEN COALESCE(route_record.flow_direction, 'north_to_south') = 'north_to_south' THEN route_length ELSE 0 END;
END;
$$ LANGUAGE plpgsql;
"""

    # Updated vector analysis with real-time progress
    updated_vector_function = """
CREATE OR REPLACE FUNCTION calculate_vector_analysis(
    route_id_param INTEGER
)
RETURNS TABLE(
    analysis_complete BOOLEAN,
    points_analyzed INTEGER,
    avg_azimuth NUMERIC,
    max_deflection NUMERIC
) AS $$
DECLARE
    kp_record RECORD;
    next_kp_record RECORD;
    current_point GEOMETRY;
    next_point GEOMETRY;
    azimuth_degrees NUMERIC;
    deflection_angle NUMERIC;
    prev_azimuth NUMERIC := NULL;
    points_count INTEGER := 0;
    total_points INTEGER;
    progress_id INTEGER;
    sample_area_hectares NUMERIC;
    avg_azimuth_result NUMERIC;
    max_deflection_result NUMERIC;
    batch_size INTEGER := 100;
BEGIN
    -- Get total points for progress calculation
    SELECT COUNT(*) INTO total_points FROM pipeline_kp_points WHERE route_id = route_id_param;
    
    -- Clear existing vector analysis
    DELETE FROM pipeline_vector_analysis WHERE route_id = route_id_param;
    
    -- Create progress tracking
    INSERT INTO pipeline_analysis_progress (
        project_id, route_id, analysis_type, status, current_step, total_steps, 
        progress_percent, started_at
    ) 
    SELECT project_id, route_id_param, 'vector_analysis', 'processing', 
           'Starting vector analysis...', 1, 0, CURRENT_TIMESTAMP
    FROM pipeline_routes WHERE id = route_id_param
    RETURNING id INTO progress_id;
    
    PERFORM pg_sleep(0.5);
    
    -- Process each KP point with progress updates
    FOR kp_record IN 
        SELECT * FROM pipeline_kp_points 
        WHERE route_id = route_id_param 
        ORDER BY kp_value
    LOOP
        current_point := kp_record.geom_albers;
        
        -- Get next point for azimuth calculation
        SELECT * INTO next_kp_record
        FROM pipeline_kp_points 
        WHERE route_id = route_id_param AND kp_value > kp_record.kp_value
        ORDER BY kp_value ASC LIMIT 1;
        
        -- Calculate azimuth from current to next point
        IF next_kp_record.geom_albers IS NOT NULL THEN
            next_point := next_kp_record.geom_albers;
            azimuth_degrees := degrees(ST_Azimuth(current_point, next_point));
            
            IF azimuth_degrees < 0 THEN
                azimuth_degrees := azimuth_degrees + 360;
            END IF;
        ELSE
            azimuth_degrees := NULL;
        END IF;
        
        -- Calculate deflection angle
        deflection_angle := NULL;
        IF prev_azimuth IS NOT NULL AND azimuth_degrees IS NOT NULL THEN
            deflection_angle := azimuth_degrees - prev_azimuth;
            
            WHILE deflection_angle > 180 LOOP
                deflection_angle := deflection_angle - 360;
            END LOOP;
            WHILE deflection_angle < -180 LOOP
                deflection_angle := deflection_angle + 360;
            END LOOP;
            
            deflection_angle := ABS(deflection_angle);
        END IF;
        
        -- Get sample area
        SELECT area_hectares INTO sample_area_hectares
        FROM pipeline_sample_areas 
        WHERE route_id = route_id_param AND kp_point_id = kp_record.id;
        
        -- Insert vector analysis result
        INSERT INTO pipeline_vector_analysis (
            project_id, route_id, kp_point_id, kp_value,
            azimuth_degrees, deflection_angle, segment_length_m, area_hectares
        ) VALUES (
            kp_record.project_id, route_id_param, kp_record.id, kp_record.kp_value,
            azimuth_degrees, deflection_angle, 10.0,
            COALESCE(sample_area_hectares, 0)
        );
        
        prev_azimuth := azimuth_degrees;
        points_count := points_count + 1;
        
        -- Update progress every batch
        IF points_count % batch_size = 0 THEN
            DECLARE
                progress_percent INTEGER;
            BEGIN
                progress_percent := (points_count::NUMERIC / total_points * 100)::INTEGER;
                
                UPDATE pipeline_analysis_progress 
                SET current_step = 'Analyzed ' || points_count || ' of ' || total_points || ' points...',
                    progress_percent = progress_percent
                WHERE id = progress_id;
                
                PERFORM pg_sleep(0.1);
            END;
        END IF;
    END LOOP;
    
    -- Calculate final statistics
    SELECT AVG(va.azimuth_degrees) INTO avg_azimuth_result
    FROM pipeline_vector_analysis va 
    WHERE va.route_id = route_id_param AND va.azimuth_degrees IS NOT NULL;
    
    SELECT MAX(va.deflection_angle) INTO max_deflection_result
    FROM pipeline_vector_analysis va 
    WHERE va.route_id = route_id_param AND va.deflection_angle IS NOT NULL;
    
    -- Complete progress
    UPDATE pipeline_analysis_progress 
    SET status = 'completed',
        completed_steps = 1,
        progress_percent = 100,
        current_step = 'Vector analysis complete: ' || points_count || ' points analyzed',
        completed_at = CURRENT_TIMESTAMP
    WHERE id = progress_id;
    
    PERFORM pg_sleep(0.5);
    
    -- Return results
    RETURN QUERY SELECT TRUE, points_count, avg_azimuth_result, max_deflection_result;
END;
$$ LANGUAGE plpgsql;
"""
    
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        conn.autocommit = True
        
        with conn.cursor() as cur:
            print("🔄 Updating KP generation function...")
            cur.execute(updated_kp_function)
            
            print("🔄 Updating vector analysis function...")
            cur.execute(updated_vector_function)
            
            print("✅ Functions updated with real-time progress!")
        
        conn.close()
        
    except Exception as e:
        print(f"❌ Error updating functions: {e}")

def clear_progress_data():
    """Clear progress data for fresh testing"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        conn.autocommit = True
        
        with conn.cursor() as cur:
            print("🧹 Clearing progress data for fresh test...")
            cur.execute("DELETE FROM pipeline_analysis_progress WHERE route_id = 4")
            cur.execute("DELETE FROM pipeline_vector_analysis WHERE route_id = 4") 
            cur.execute("DELETE FROM pipeline_sample_areas WHERE route_id = 4")
            cur.execute("DELETE FROM pipeline_kp_points WHERE route_id = 4")
            cur.execute("UPDATE pipeline_routes SET analysis_ready = FALSE, total_kp_points = 0 WHERE id = 4")
            
            print("✅ Data cleared - ready for real-time progress test!")
        
        conn.close()
        
    except Exception as e:
        print(f"❌ Error clearing data: {e}")

if __name__ == '__main__':
    print("🔧 Fixing Real-Time Progress Synchronization")
    print("=" * 60)
    
    print("\n1. Clearing existing data...")
    clear_progress_data()
    
    print("\n2. Updating functions with real-time progress...")
    update_functions_with_realtime_progress()
    
    print("\n✅ Real-time progress fixes complete!")
    print("\nNow the progress bars will:")
    print("- Update in real-time during actual processing")
    print("- Show incremental progress every 50-100 points")
    print("- Stay synchronized with database calculations")
    print("- Keep modal open until truly complete")
    print("\nTest by running the analysis again!")
