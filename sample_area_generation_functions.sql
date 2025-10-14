-- =====================================================================================
-- SAMPLE AREA GENERATION FUNCTIONS - PostGIS Implementation
-- =====================================================================================
-- Converts QGIS Sample Area Creator plugin workflow to PostGIS functions
-- Implements: KP Points → ROW Buffer → Voronoi Polygons → Clipped Sample Areas
-- Coordinate System: EPSG:3005 (BC Albers) for Canada-wide analysis

-- =====================================================================================
-- 1. GENERATE KP POINTS AT 10M INTERVALS ALONG ROUTES
-- =====================================================================================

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
        project_id, route_id, analysis_type, status, current_step, total_steps
    ) VALUES (
        route_record.project_id, route_id_param, 'sample_areas', 'processing', 
        'Generating KP points at 10m intervals...', 5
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
        IF route_record.flow_direction = 'north_to_south' THEN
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
    
    -- Update progress
    UPDATE pipeline_analysis_progress 
    SET completed_steps = 1, progress_percent = 20,
        current_step = format('Generated %s KP points at %sm intervals', points_count, interval_meters)
    WHERE id = progress_id;
    
    -- Return results
    RETURN QUERY SELECT 
        points_count,
        route_length,
        CASE WHEN route_record.flow_direction = 'north_to_south' THEN 0 ELSE route_length END,
        CASE WHEN route_record.flow_direction = 'north_to_south' THEN route_length ELSE 0 END;
END;
$$ LANGUAGE plpgsql;

-- =====================================================================================
-- 2. CREATE ROW BUFFER USING PROJECT ROW WIDTH
-- =====================================================================================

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
    project_record RECORD;
    route_geom_albers GEOMETRY;
    buffer_geom GEOMETRY;
    buffer_area NUMERIC;
    progress_id INTEGER;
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
    
    -- Get progress tracking record
    SELECT id INTO progress_id
    FROM pipeline_analysis_progress 
    WHERE route_id = route_id_param AND analysis_type = 'sample_areas'
    ORDER BY created_at DESC LIMIT 1;
    
    -- Update progress
    UPDATE pipeline_analysis_progress 
    SET completed_steps = 2, progress_percent = 40,
        current_step = format('Creating %sm ROW buffer for %s...', 
                             route_record.row_width_meters, route_record.project_name)
    WHERE id = progress_id;
    
    -- Get route geometry in BC Albers
    route_geom_albers := route_record.geom_albers;
    IF route_geom_albers IS NULL THEN
        route_geom_albers := ST_Transform(route_record.geom, 3005);
    END IF;
    
    -- Create buffer using project ROW width
    buffer_geom := ST_Buffer(
        route_geom_albers, 
        route_record.row_width_meters / 2.0, -- Half width on each side
        'endcap=round join=round'
    );
    
    -- Calculate buffer area
    buffer_area := ST_Area(buffer_geom);
    
    -- Store buffer geometry (we'll add a ROW buffer table if needed)
    -- For now, we'll use it in the next step
    
    -- Return results
    RETURN QUERY SELECT 
        TRUE,
        buffer_area,
        route_record.row_width_meters;
END;
$$ LANGUAGE plpgsql;

-- =====================================================================================
-- 3. GENERATE VORONOI POLYGONS FROM KP POINTS
-- =====================================================================================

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
    
    -- Collect all KP points into a single geometry
    SELECT ST_Collect(geom_albers) INTO kp_points_geom
    FROM pipeline_kp_points 
    WHERE route_id = route_id_param
    ORDER BY kp_value;
    
    -- Create bounding box with buffer for Voronoi generation
    kp_points_geom := ST_Buffer(kp_points_geom, buffer_distance);
    
    -- Generate Voronoi polygons
    voronoi_collection := ST_VoronoiPolygons(
        (SELECT ST_Collect(geom_albers) FROM pipeline_kp_points WHERE route_id = route_id_param),
        0.0, -- No tolerance
        ST_Envelope(kp_points_geom) -- Bounding box
    );
    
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
        -- We'll store this in a temporary table or use it directly in clipping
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

-- =====================================================================================
-- 4. CLIP VORONOI POLYGONS TO ROW BOUNDARY
-- =====================================================================================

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
    
    -- Create ROW buffer
    row_buffer_geom := ST_Buffer(
        route_record.geom_albers, 
        route_record.row_width_meters / 2.0,
        'endcap=round join=round'
    );
    
    -- Get all KP points for Voronoi generation
    SELECT ST_Collect(geom_albers) INTO kp_points_geom
    FROM pipeline_kp_points 
    WHERE route_id = route_id_param
    ORDER BY kp_value;
    
    -- Generate Voronoi polygons with extended boundary
    voronoi_collection := ST_VoronoiPolygons(
        kp_points_geom,
        0.0,
        ST_Envelope(ST_Buffer(kp_points_geom, route_record.row_width_meters * 2))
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

-- =====================================================================================
-- 5. UPDATE PROGRESS TRACKING AND COMPLETE SAMPLE AREA GENERATION
-- =====================================================================================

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
    
    -- Update progress to completed
    UPDATE pipeline_analysis_progress 
    SET status = 'completed',
        completed_steps = 5,
        progress_percent = 100,
        current_step = format('Sample area generation complete: %s KP points, %s sample areas (%.2f ha)', 
                             kp_count, area_count, total_area),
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

-- =====================================================================================
-- MASTER FUNCTION - COMPLETE SAMPLE AREA WORKFLOW
-- =====================================================================================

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
    
    -- Return comprehensive results
    RETURN QUERY SELECT 
        TRUE,
        step1_result.points_created,
        step4_result.sample_areas_created,
        step4_result.total_area_hectares,
        step5_result.processing_time_seconds,
        format('Sample area generation completed for %s: %s KP points at %sm intervals, %s sample areas covering %.2f hectares', 
               route_name, step1_result.points_created, kp_interval_meters, 
               step4_result.sample_areas_created, step4_result.total_area_hectares);
END;
$$ LANGUAGE plpgsql;

-- =====================================================================================
-- UTILITY FUNCTIONS
-- =====================================================================================

-- Function to get sample area generation status
CREATE OR REPLACE FUNCTION get_sample_area_status(route_id_param INTEGER)
RETURNS TABLE(
    status VARCHAR,
    progress_percent INTEGER,
    current_step VARCHAR,
    kp_points INTEGER,
    sample_areas INTEGER,
    started_at TIMESTAMP,
    estimated_completion TIMESTAMP
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        p.status,
        p.progress_percent,
        p.current_step,
        COALESCE((SELECT COUNT(*)::INTEGER FROM pipeline_kp_points WHERE route_id = route_id_param), 0),
        COALESCE((SELECT COUNT(*)::INTEGER FROM pipeline_sample_areas WHERE route_id = route_id_param), 0),
        p.started_at,
        p.estimated_completion
    FROM pipeline_analysis_progress p
    WHERE p.route_id = route_id_param 
      AND p.analysis_type = 'sample_areas'
    ORDER BY p.created_at DESC
    LIMIT 1;
END;
$$ LANGUAGE plpgsql;

-- =====================================================================================
-- COMMENTS AND DOCUMENTATION
-- =====================================================================================

COMMENT ON FUNCTION generate_kp_points IS 'Generate KP points at specified intervals along pipeline route';
COMMENT ON FUNCTION create_row_buffer IS 'Create ROW buffer using project-specified width';
COMMENT ON FUNCTION generate_voronoi_polygons IS 'Generate Voronoi polygons from KP points';
COMMENT ON FUNCTION clip_voronoi_to_row IS 'Clip Voronoi polygons to ROW boundary creating sample areas';
COMMENT ON FUNCTION complete_sample_area_generation IS 'Complete sample area generation and update progress';
COMMENT ON FUNCTION generate_complete_sample_areas IS 'Master function to run complete sample area workflow';
COMMENT ON FUNCTION get_sample_area_status IS 'Get current status of sample area generation process';
