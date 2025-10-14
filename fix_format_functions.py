#!/usr/bin/env python3
"""
Fix PostgreSQL format() function calls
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

def fix_all_format_functions():
    """Fix all functions with PostgreSQL format() issues"""
    
    functions_to_fix = [
        # Fix generate_kp_points function
        """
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
BEGIN
    -- Get route information
    SELECT r.*, p.flow_direction, p.kp_start_location 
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
        'Generating KP points at 10m intervals...', 5, CURRENT_TIMESTAMP
    ) RETURNING id INTO progress_id;
    
    -- Get route geometry in BC Albers
    route_geom_albers := route_record.geom_albers;
    IF route_geom_albers IS NULL THEN
        route_geom_albers := ST_Transform(route_record.geom, 3005);
    END IF;
    
    -- Calculate total route length
    route_length := ST_Length(route_geom_albers);
    
    -- Clear existing KP points for this route
    DELETE FROM pipeline_kp_points WHERE route_id = route_id_param;
    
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
    END LOOP;
    
    -- Update route with KP point count
    UPDATE pipeline_routes 
    SET total_kp_points = points_count, analysis_ready = TRUE
    WHERE id = route_id_param;
    
    -- Update progress (FIXED: removed problematic format)
    UPDATE pipeline_analysis_progress 
    SET completed_steps = 1, progress_percent = 20,
        current_step = 'Generated ' || points_count || ' KP points at ' || interval_meters || 'm intervals'
    WHERE id = progress_id;
    
    -- Return results
    RETURN QUERY SELECT 
        points_count,
        route_length,
        CASE WHEN COALESCE(route_record.flow_direction, 'north_to_south') = 'north_to_south' THEN 0 ELSE route_length END,
        CASE WHEN COALESCE(route_record.flow_direction, 'north_to_south') = 'north_to_south' THEN route_length ELSE 0 END;
END;
$$ LANGUAGE plpgsql;
        """,
        
        # Fix create_row_buffer function
        """
CREATE OR REPLACE FUNCTION create_row_buffer(
    route_id_param INTEGER
)
RETURNS TABLE(
    buffer_created BOOLEAN,
    buffer_area_m2 NUMERIC,
    row_width_used NUMERIC
) AS $$
DECLARE
    route_record RECORD;
    route_geom_albers GEOMETRY;
    buffer_geom GEOMETRY;
    buffer_area NUMERIC;
    progress_id INTEGER;
    row_width NUMERIC;
BEGIN
    -- Get route and project information
    SELECT r.*, p.row_width_meters, p.project_name
    INTO route_record
    FROM pipeline_routes r
    JOIN pipeline_projects p ON r.project_id = p.id
    WHERE r.id = route_id_param;
    
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Route not found: %', route_id_param;
    END IF;
    
    -- Use default ROW width if not set
    row_width := COALESCE(route_record.row_width_meters, 30.0);
    
    -- Get progress tracking record
    SELECT id INTO progress_id
    FROM pipeline_analysis_progress 
    WHERE route_id = route_id_param AND analysis_type = 'sample_areas'
    ORDER BY created_at DESC LIMIT 1;
    
    -- Update progress (FIXED: removed problematic format)
    UPDATE pipeline_analysis_progress 
    SET completed_steps = 2, progress_percent = 40,
        current_step = 'Creating ' || row_width || 'm ROW buffer for ' || COALESCE(route_record.project_name, 'route')
    WHERE id = progress_id;
    
    -- Get route geometry in BC Albers
    route_geom_albers := route_record.geom_albers;
    IF route_geom_albers IS NULL THEN
        route_geom_albers := ST_Transform(route_record.geom, 3005);
    END IF;
    
    -- Create buffer using project ROW width
    buffer_geom := ST_Buffer(
        route_geom_albers, 
        row_width / 2.0, -- Half width on each side
        'endcap=round join=round'
    );
    
    -- Calculate buffer area
    buffer_area := ST_Area(buffer_geom);
    
    -- Return results
    RETURN QUERY SELECT 
        TRUE,
        buffer_area,
        row_width;
END;
$$ LANGUAGE plpgsql;
        """,
        
        # Fix clip_voronoi_to_row function
        """
CREATE OR REPLACE FUNCTION clip_voronoi_to_row(
    route_id_param INTEGER
)
RETURNS TABLE(
    sample_areas_created INTEGER,
    total_area_hectares NUMERIC
) AS $$
DECLARE
    route_record RECORD;
    row_buffer_geom GEOMETRY;
    kp_points_geom GEOMETRY;
    voronoi_collection GEOMETRY;
    voronoi_polygon GEOMETRY;
    clipped_polygon GEOMETRY;
    kp_point_record RECORD;
    sample_areas_count INTEGER := 0;
    total_area NUMERIC := 0;
    polygon_area NUMERIC;
    progress_id INTEGER;
    row_width NUMERIC;
BEGIN
    -- Get route and project information
    SELECT r.*, p.row_width_meters, p.project_name
    INTO route_record
    FROM pipeline_routes r
    JOIN pipeline_projects p ON r.project_id = p.id
    WHERE r.id = route_id_param;
    
    -- Use default ROW width if not set
    row_width := COALESCE(route_record.row_width_meters, 30.0);
    
    -- Get progress tracking record
    SELECT id INTO progress_id
    FROM pipeline_analysis_progress 
    WHERE route_id = route_id_param AND analysis_type = 'sample_areas'
    ORDER BY created_at DESC LIMIT 1;
    
    -- Update progress
    UPDATE pipeline_analysis_progress 
    SET completed_steps = 4, progress_percent = 80,
        current_step = 'Clipping Voronoi polygons to ROW boundary...'
    WHERE id = progress_id;
    
    -- Create ROW buffer
    row_buffer_geom := ST_Buffer(
        COALESCE(route_record.geom_albers, ST_Transform(route_record.geom, 3005)), 
        row_width / 2.0,
        'endcap=round join=round'
    );
    
    -- Get all KP points for Voronoi generation
    SELECT ST_Collect(geom_albers ORDER BY kp_value) INTO kp_points_geom
    FROM pipeline_kp_points 
    WHERE route_id = route_id_param;
    
    -- Generate Voronoi polygons with extended boundary
    voronoi_collection := ST_VoronoiPolygons(
        kp_points_geom,
        0.0,
        ST_Envelope(ST_Buffer(kp_points_geom, row_width * 2))
    );
    
    -- Clear existing sample areas for this route
    DELETE FROM pipeline_sample_areas WHERE route_id = route_id_param;
    
    -- Process each Voronoi polygon
    FOR i IN 1..ST_NumGeometries(voronoi_collection) LOOP
        voronoi_polygon := ST_GeometryN(voronoi_collection, i);
        
        -- Find the KP point closest to this Voronoi polygon centroid
        SELECT * INTO kp_point_record
        FROM pipeline_kp_points kp
        WHERE kp.route_id = route_id_param
        ORDER BY ST_Distance(kp.geom_albers, ST_Centroid(voronoi_polygon))
        LIMIT 1;
        
        -- Clip Voronoi polygon to ROW buffer
        clipped_polygon := ST_Intersection(voronoi_polygon, row_buffer_geom);
        
        -- Only keep polygons (not lines or points from intersection)
        IF ST_GeometryType(clipped_polygon) IN ('ST_Polygon', 'ST_MultiPolygon') AND 
           ST_Area(clipped_polygon) > 0 THEN
            
            polygon_area := ST_Area(clipped_polygon);
            total_area := total_area + polygon_area;
            
            -- Insert sample area
            INSERT INTO pipeline_sample_areas (
                project_id, route_id, kp_point_id, kp_value,
                area_m2, area_hectares,
                geom_albers, geom_wgs84
            ) VALUES (
                route_record.project_id, route_id_param, kp_point_record.id, kp_point_record.kp_value,
                polygon_area, polygon_area / 10000.0, -- Convert to hectares
                clipped_polygon, ST_Transform(clipped_polygon, 4326)
            );
            
            sample_areas_count := sample_areas_count + 1;
        END IF;
    END LOOP;
    
    -- Update progress (FIXED: removed problematic format)
    UPDATE pipeline_analysis_progress 
    SET current_step = 'Created ' || sample_areas_count || ' sample areas totaling ' || 
                      ROUND((total_area / 10000.0)::numeric, 2) || ' hectares'
    WHERE id = progress_id;
    
    -- Return results
    RETURN QUERY SELECT sample_areas_count, total_area / 10000.0;
END;
$$ LANGUAGE plpgsql;
        """,
        
        # Fix complete_sample_area_generation function
        """
CREATE OR REPLACE FUNCTION complete_sample_area_generation(
    route_id_param INTEGER
)
RETURNS TABLE(
    success BOOLEAN,
    total_kp_points INTEGER,
    total_sample_areas INTEGER,
    total_area_hectares NUMERIC,
    processing_time_seconds NUMERIC
) AS $$
DECLARE
    kp_count INTEGER;
    area_count INTEGER;
    total_area NUMERIC;
    progress_record RECORD;
    processing_time NUMERIC;
BEGIN
    -- Get final counts
    SELECT COUNT(*) INTO kp_count
    FROM pipeline_kp_points WHERE route_id = route_id_param;
    
    SELECT COUNT(*), COALESCE(SUM(area_hectares), 0) 
    INTO area_count, total_area
    FROM pipeline_sample_areas WHERE route_id = route_id_param;
    
    -- Get progress record
    SELECT * INTO progress_record
    FROM pipeline_analysis_progress 
    WHERE route_id = route_id_param AND analysis_type = 'sample_areas'
    ORDER BY created_at DESC LIMIT 1;
    
    -- Calculate processing time
    processing_time := EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - progress_record.started_at));
    
    -- Update progress to completed (FIXED: removed problematic format)
    UPDATE pipeline_analysis_progress 
    SET status = 'completed',
        completed_steps = 5,
        progress_percent = 100,
        current_step = 'Sample area generation complete: ' || kp_count || ' KP points, ' || 
                      area_count || ' sample areas (' || ROUND(total_area::numeric, 2) || ' ha)',
        completed_at = CURRENT_TIMESTAMP
    WHERE id = progress_record.id;
    
    -- Mark sample areas as analysis ready
    UPDATE pipeline_sample_areas 
    SET analysis_complete = TRUE 
    WHERE route_id = route_id_param;
    
    -- Update route status
    UPDATE pipeline_routes 
    SET analysis_ready = TRUE 
    WHERE id = route_id_param;
    
    -- Return results
    RETURN QUERY SELECT 
        TRUE,
        kp_count,
        area_count,
        total_area,
        processing_time;
END;
$$ LANGUAGE plpgsql;
        """
    ]
    
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        conn.autocommit = True
        
        with conn.cursor() as cur:
            for i, func_sql in enumerate(functions_to_fix, 1):
                cur.execute(func_sql)
                print(f"✅ Fixed function {i}")
        
        conn.close()
        print("✅ All format() functions fixed!")
        
    except Exception as e:
        print(f"❌ Error fixing functions: {e}")

if __name__ == '__main__':
    print("Fixing PostgreSQL format() function calls...")
    fix_all_format_functions()
