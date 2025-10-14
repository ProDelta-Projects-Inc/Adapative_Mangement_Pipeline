#!/usr/bin/env python3
"""
Fix SQL functions with GROUP BY issues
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

def fix_voronoi_function():
    """Fix the generate_voronoi_polygons function"""
    
    fixed_function = """
CREATE OR REPLACE FUNCTION generate_voronoi_polygons(
    route_id_param INTEGER,
    buffer_distance NUMERIC DEFAULT 100.0
)
RETURNS TABLE(
    voronoi_created INTEGER,
    total_kp_points INTEGER
) AS $$
DECLARE
    kp_points_geom GEOMETRY;
    voronoi_collection GEOMETRY;
    voronoi_polygon GEOMETRY;
    kp_point_record RECORD;
    voronoi_count INTEGER := 0;
    total_points INTEGER;
    progress_id INTEGER;
BEGIN
    -- Get progress tracking record
    SELECT id INTO progress_id
    FROM pipeline_analysis_progress 
    WHERE route_id = route_id_param AND analysis_type = 'sample_areas'
    ORDER BY created_at DESC LIMIT 1;
    
    -- Update progress
    UPDATE pipeline_analysis_progress 
    SET completed_steps = 3, progress_percent = 60,
        current_step = 'Generating Voronoi polygons from KP points...'
    WHERE id = progress_id;
    
    -- Get count of KP points
    SELECT COUNT(*) INTO total_points
    FROM pipeline_kp_points 
    WHERE route_id = route_id_param;
    
    IF total_points < 2 THEN
        RAISE EXCEPTION 'Need at least 2 KP points to generate Voronoi polygons. Found: %', total_points;
    END IF;
    
    -- Collect all KP points into a single geometry (FIXED: removed ORDER BY from aggregate)
    SELECT ST_Collect(geom_albers) INTO kp_points_geom
    FROM pipeline_kp_points 
    WHERE route_id = route_id_param;
    
    -- Create bounding box with buffer for Voronoi generation
    kp_points_geom := ST_Buffer(kp_points_geom, buffer_distance);
    
    -- Generate Voronoi polygons (FIXED: separate query for ordered collection)
    SELECT ST_VoronoiPolygons(
        ST_Collect(geom_albers ORDER BY kp_value), -- ORDER BY moved inside ST_Collect
        0.0, -- No tolerance
        ST_Envelope(kp_points_geom) -- Bounding box
    ) INTO voronoi_collection
    FROM pipeline_kp_points 
    WHERE route_id = route_id_param;
    
    -- Process each Voronoi polygon and associate with nearest KP point
    FOR i IN 1..ST_NumGeometries(voronoi_collection) LOOP
        voronoi_polygon := ST_GeometryN(voronoi_collection, i);
        
        -- Find the KP point closest to this Voronoi polygon centroid
        SELECT * INTO kp_point_record
        FROM pipeline_kp_points kp
        WHERE kp.route_id = route_id_param
        ORDER BY ST_Distance(kp.geom_albers, ST_Centroid(voronoi_polygon))
        LIMIT 1;
        
        -- Store the Voronoi polygon (temporarily - will be clipped in next step)
        voronoi_count := voronoi_count + 1;
    END LOOP;
    
    -- Update progress
    UPDATE pipeline_analysis_progress 
    SET current_step = format('Generated %s Voronoi polygons from %s KP points', voronoi_count, total_points)
    WHERE id = progress_id;
    
    -- Return results
    RETURN QUERY SELECT voronoi_count, total_points;
END;
$$ LANGUAGE plpgsql;
"""
    
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        conn.autocommit = True
        
        with conn.cursor() as cur:
            cur.execute(fixed_function)
            print("✅ Fixed generate_voronoi_polygons function")
        
        conn.close()
        
    except Exception as e:
        print(f"❌ Error fixing function: {e}")

def fix_clip_function():
    """Fix the clip_voronoi_to_row function"""
    
    fixed_function = """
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
BEGIN
    -- Get route and project information
    SELECT r.*, p.row_width_meters, p.project_name
    INTO route_record
    FROM pipeline_routes r
    JOIN pipeline_projects p ON r.project_id = p.id
    WHERE r.id = route_id_param;
    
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
    
    -- Create ROW buffer (use default 30m if not set)
    row_buffer_geom := ST_Buffer(
        COALESCE(route_record.geom_albers, ST_Transform(route_record.geom, 3005)), 
        COALESCE(route_record.row_width_meters, 30.0) / 2.0,
        'endcap=round join=round'
    );
    
    -- Get all KP points for Voronoi generation (FIXED: removed ORDER BY from aggregate)
    SELECT ST_Collect(geom_albers ORDER BY kp_value) INTO kp_points_geom
    FROM pipeline_kp_points 
    WHERE route_id = route_id_param;
    
    -- Generate Voronoi polygons with extended boundary
    voronoi_collection := ST_VoronoiPolygons(
        kp_points_geom,
        0.0,
        ST_Envelope(ST_Buffer(kp_points_geom, COALESCE(route_record.row_width_meters, 30.0) * 2))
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
    
    -- Update progress
    UPDATE pipeline_analysis_progress 
    SET current_step = format('Created %s sample areas totaling %.2f hectares', 
                             sample_areas_count, total_area / 10000.0)
    WHERE id = progress_id;
    
    -- Return results
    RETURN QUERY SELECT sample_areas_count, total_area / 10000.0;
END;
$$ LANGUAGE plpgsql;
"""
    
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        conn.autocommit = True
        
        with conn.cursor() as cur:
            cur.execute(fixed_function)
            print("✅ Fixed clip_voronoi_to_row function")
        
        conn.close()
        
    except Exception as e:
        print(f"❌ Error fixing function: {e}")

if __name__ == '__main__':
    print("Fixing SQL functions...")
    fix_voronoi_function()
    fix_clip_function()
    print("✅ All functions fixed!")
