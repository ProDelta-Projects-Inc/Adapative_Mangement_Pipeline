#!/usr/bin/env python3
"""
Fix the vector analysis function variable scope issue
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

def fix_vector_analysis_function():
    """Fix the calculate_vector_analysis function"""
    
    fixed_function = """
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
    prev_point GEOMETRY;
    current_point GEOMETRY;
    next_point GEOMETRY;
    azimuth_degrees NUMERIC;
    deflection_angle NUMERIC;
    points_count INTEGER := 0;
    progress_id INTEGER;
    sample_area_hectares NUMERIC; -- FIXED: Properly declared variable
BEGIN
    -- Clear existing vector analysis for this route
    DELETE FROM pipeline_vector_analysis WHERE route_id = route_id_param;
    
    -- Create progress tracking
    INSERT INTO pipeline_analysis_progress (
        project_id, route_id, analysis_type, status, current_step, total_steps, started_at
    ) 
    SELECT project_id, route_id_param, 'vector_analysis', 'processing', 
           'Calculating azimuth and deflection angles...', 1, CURRENT_TIMESTAMP
    FROM pipeline_routes WHERE id = route_id_param
    RETURNING id INTO progress_id;
    
    -- Process each KP point in order
    FOR kp_record IN 
        SELECT * FROM pipeline_kp_points 
        WHERE route_id = route_id_param 
        ORDER BY kp_value
    LOOP
        current_point := kp_record.geom_albers;
        
        -- Get previous point for azimuth calculation
        SELECT geom_albers INTO prev_point
        FROM pipeline_kp_points 
        WHERE route_id = route_id_param AND kp_value < kp_record.kp_value
        ORDER BY kp_value DESC LIMIT 1;
        
        -- Get next point for deflection calculation
        SELECT geom_albers INTO next_point
        FROM pipeline_kp_points 
        WHERE route_id = route_id_param AND kp_value > kp_record.kp_value
        ORDER BY kp_value ASC LIMIT 1;
        
        -- Calculate azimuth (bearing from previous point to current point)
        IF prev_point IS NOT NULL THEN
            azimuth_degrees := degrees(ST_Azimuth(prev_point, current_point));
            -- Normalize to 0-360 degrees
            IF azimuth_degrees < 0 THEN
                azimuth_degrees := azimuth_degrees + 360;
            END IF;
        ELSE
            azimuth_degrees := NULL; -- First point has no previous point
        END IF;
        
        -- Calculate deflection angle (change in direction)
        deflection_angle := NULL;
        IF prev_point IS NOT NULL AND next_point IS NOT NULL THEN
            DECLARE
                azimuth_in NUMERIC;
                azimuth_out NUMERIC;
            BEGIN
                azimuth_in := degrees(ST_Azimuth(prev_point, current_point));
                azimuth_out := degrees(ST_Azimuth(current_point, next_point));
                
                -- Calculate deflection angle
                deflection_angle := azimuth_out - azimuth_in;
                
                -- Normalize to -180 to +180 degrees
                WHILE deflection_angle > 180 LOOP
                    deflection_angle := deflection_angle - 360;
                END LOOP;
                WHILE deflection_angle < -180 LOOP
                    deflection_angle := deflection_angle + 360;
                END LOOP;
                
                -- Take absolute value for analysis
                deflection_angle := ABS(deflection_angle);
            END;
        END IF;
        
        -- Get sample area for this KP point (FIXED: Proper variable assignment)
        SELECT area_hectares INTO sample_area_hectares
        FROM pipeline_sample_areas 
        WHERE route_id = route_id_param AND kp_point_id = kp_record.id;
        
        -- Insert vector analysis result
        INSERT INTO pipeline_vector_analysis (
            project_id, route_id, kp_point_id, kp_value,
            azimuth_degrees, deflection_angle, segment_length_m, area_hectares
        ) VALUES (
            kp_record.project_id, route_id_param, kp_record.id, kp_record.kp_value,
            azimuth_degrees, deflection_angle, 10.0, -- 10m segments
            COALESCE(sample_area_hectares, 0) -- FIXED: Now uses properly assigned variable
        );
        
        points_count := points_count + 1;
    END LOOP;
    
    -- Update progress to completed
    UPDATE pipeline_analysis_progress 
    SET status = 'completed',
        completed_steps = 1,
        progress_percent = 100,
        current_step = 'Vector analysis complete: ' || points_count || ' points analyzed',
        completed_at = CURRENT_TIMESTAMP
    WHERE id = progress_id;
    
    -- Return summary statistics
    RETURN QUERY 
    SELECT 
        TRUE,
        points_count,
        (SELECT AVG(azimuth_degrees) FROM pipeline_vector_analysis WHERE route_id = route_id_param AND azimuth_degrees IS NOT NULL),
        (SELECT MAX(deflection_angle) FROM pipeline_vector_analysis WHERE route_id = route_id_param AND deflection_angle IS NOT NULL);
END;
$$ LANGUAGE plpgsql;
"""
    
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        conn.autocommit = True
        
        with conn.cursor() as cur:
            cur.execute(fixed_function)
            print("✅ Fixed calculate_vector_analysis function")
        
        conn.close()
        
    except Exception as e:
        print(f"❌ Error fixing function: {e}")

if __name__ == '__main__':
    print("Fixing vector analysis function...")
    fix_vector_analysis_function()
