#!/usr/bin/env python3
"""
Fix the azimuth calculation and column reference issues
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
    """Fix the calculate_vector_analysis function with proper azimuth calculation"""
    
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
    next_kp_record RECORD;
    current_point GEOMETRY;
    next_point GEOMETRY;
    azimuth_degrees NUMERIC;
    deflection_angle NUMERIC;
    prev_azimuth NUMERIC := NULL;
    points_count INTEGER := 0;
    progress_id INTEGER;
    sample_area_hectares NUMERIC;
    avg_azimuth_result NUMERIC;
    max_deflection_result NUMERIC;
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
    
    -- Process each KP point in order (using QGIS-style azimuth calculation)
    FOR kp_record IN 
        SELECT * FROM pipeline_kp_points 
        WHERE route_id = route_id_param 
        ORDER BY kp_value
    LOOP
        current_point := kp_record.geom_albers;
        
        -- Get next point for azimuth calculation (QGIS style: current to next)
        SELECT * INTO next_kp_record
        FROM pipeline_kp_points 
        WHERE route_id = route_id_param AND kp_value > kp_record.kp_value
        ORDER BY kp_value ASC LIMIT 1;
        
        -- Calculate azimuth from current point to next point (like QGIS formula)
        IF next_kp_record.geom_albers IS NOT NULL THEN
            next_point := next_kp_record.geom_albers;
            azimuth_degrees := degrees(ST_Azimuth(current_point, next_point));
            
            -- Normalize to 0-360 degrees
            IF azimuth_degrees < 0 THEN
                azimuth_degrees := azimuth_degrees + 360;
            END IF;
        ELSE
            azimuth_degrees := NULL; -- Last point has no next point
        END IF;
        
        -- Calculate deflection angle (change in direction from previous segment)
        deflection_angle := NULL;
        IF prev_azimuth IS NOT NULL AND azimuth_degrees IS NOT NULL THEN
            deflection_angle := azimuth_degrees - prev_azimuth;
            
            -- Normalize to -180 to +180 degrees
            WHILE deflection_angle > 180 LOOP
                deflection_angle := deflection_angle - 360;
            END LOOP;
            WHILE deflection_angle < -180 LOOP
                deflection_angle := deflection_angle + 360;
            END LOOP;
            
            -- Take absolute value for analysis
            deflection_angle := ABS(deflection_angle);
        END IF;
        
        -- Get sample area for this KP point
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
            COALESCE(sample_area_hectares, 0)
        );
        
        -- Store current azimuth for next iteration's deflection calculation
        prev_azimuth := azimuth_degrees;
        points_count := points_count + 1;
    END LOOP;
    
    -- Calculate summary statistics (FIXED: Use explicit column references)
    SELECT AVG(va.azimuth_degrees) INTO avg_azimuth_result
    FROM pipeline_vector_analysis va 
    WHERE va.route_id = route_id_param AND va.azimuth_degrees IS NOT NULL;
    
    SELECT MAX(va.deflection_angle) INTO max_deflection_result
    FROM pipeline_vector_analysis va 
    WHERE va.route_id = route_id_param AND va.deflection_angle IS NOT NULL;
    
    -- Update progress to completed
    UPDATE pipeline_analysis_progress 
    SET status = 'completed',
        completed_steps = 1,
        progress_percent = 100,
        current_step = 'Vector analysis complete: ' || points_count || ' points analyzed',
        completed_at = CURRENT_TIMESTAMP
    WHERE id = progress_id;
    
    -- Return summary statistics (FIXED: Use local variables)
    RETURN QUERY SELECT 
        TRUE,
        points_count,
        avg_azimuth_result,
        max_deflection_result;
END;
$$ LANGUAGE plpgsql;

COMMENT ON FUNCTION calculate_vector_analysis IS 'Calculate azimuth and deflection angles using QGIS-style current-to-next point method';
"""
    
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        conn.autocommit = True
        
        with conn.cursor() as cur:
            cur.execute(fixed_function)
            print("✅ Fixed calculate_vector_analysis function with QGIS-style azimuth calculation")
        
        conn.close()
        
    except Exception as e:
        print(f"❌ Error fixing function: {e}")

if __name__ == '__main__':
    print("Fixing vector analysis function with QGIS-style azimuth calculation...")
    fix_vector_analysis_function()
