-- =====================================================================================
-- TERRAIN SAMPLING ANALYSIS FUNCTION
-- =====================================================================================
-- Function to sample elevation, slope, and slope_aspect along a pipeline route
-- Uses the NTS catalog system for efficient raster discovery and sampling

-- =====================================================================================
-- 1. CREATE TERRAIN ANALYSIS RESULTS TABLE
-- =====================================================================================
CREATE TABLE IF NOT EXISTS pipeline_terrain_analysis (
    id SERIAL PRIMARY KEY,
    project_id INTEGER NOT NULL,
    route_id INTEGER NOT NULL,
    sample_point_id INTEGER,
    kp_value NUMERIC,
    longitude NUMERIC,
    latitude NUMERIC,
    nts_snrc VARCHAR(10),
    elevation_m NUMERIC,
    slope_degrees NUMERIC,
    slope_aspect_degrees NUMERIC,
    sample_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY (project_id) REFERENCES pipeline_projects(id) ON DELETE CASCADE
);

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_terrain_analysis_route ON pipeline_terrain_analysis (route_id);
CREATE INDEX IF NOT EXISTS idx_terrain_analysis_project ON pipeline_terrain_analysis (project_id);
CREATE INDEX IF NOT EXISTS idx_terrain_analysis_nts ON pipeline_terrain_analysis (nts_snrc);

-- =====================================================================================
-- 2. CREATE SAMPLE POINTS TABLE (lightweight KP points for sampling)
-- =====================================================================================
CREATE TABLE IF NOT EXISTS pipeline_sample_points (
    id SERIAL PRIMARY KEY,
    project_id INTEGER NOT NULL,
    route_id INTEGER NOT NULL,
    kp_value NUMERIC NOT NULL,
    distance_from_start NUMERIC,
    longitude NUMERIC NOT NULL,
    latitude NUMERIC NOT NULL,
    geom_albers GEOMETRY(POINT, 3005),
    nts_snrc VARCHAR(10),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY (project_id) REFERENCES pipeline_projects(id) ON DELETE CASCADE
);

-- Spatial index
CREATE INDEX IF NOT EXISTS idx_sample_points_geom ON pipeline_sample_points USING GIST (geom_albers);
CREATE INDEX IF NOT EXISTS idx_sample_points_route ON pipeline_sample_points (route_id);

-- =====================================================================================
-- 3. MAIN TERRAIN SAMPLING FUNCTION
-- =====================================================================================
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
    sample_point RECORD;
    nts_tile VARCHAR(10);
    elevation_value NUMERIC;
    slope_value NUMERIC;
    aspect_value NUMERIC;
    points_created INTEGER := 0;
    elevation_count INTEGER := 0;
    slope_count INTEGER := 0;
    aspect_count INTEGER := 0;
    tiles_used INTEGER := 0;
    start_time TIMESTAMP;
    route_length NUMERIC;
    current_distance NUMERIC := 0;
    point_geom GEOMETRY;
    point_lon NUMERIC;
    point_lat NUMERIC;
    kp_value NUMERIC;
    used_tiles TEXT[] := '{}';
BEGIN
    start_time := CURRENT_TIMESTAMP;
    
    -- Get route information
    SELECT r.*, p.project_name, p.flow_direction 
    INTO route_record
    FROM pipeline_routes r
    JOIN pipeline_projects p ON r.project_id = p.id
    WHERE r.id = route_id_param;
    
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Route not found: %', route_id_param;
    END IF;
    
    RAISE NOTICE 'Starting terrain analysis for route: % (Project: %)', 
                 COALESCE(route_record.route_name, 'Route ' || route_id_param), 
                 route_record.project_name;
    
    -- Clear existing data for this route
    DELETE FROM pipeline_sample_points WHERE route_id = route_id_param;
    DELETE FROM pipeline_terrain_analysis WHERE route_id = route_id_param;
    
    -- Get route geometry in BC Albers
    IF route_record.geom_albers IS NULL THEN
        route_record.geom_albers := ST_Transform(route_record.geom, 3005);
    END IF;
    
    -- Calculate total route length
    route_length := ST_Length(route_record.geom_albers);
    
    RAISE NOTICE 'Route length: %.2f km, Sample interval: %.0f m', 
                 route_length / 1000.0, sample_interval_meters;
    
    -- Generate sample points along the route
    WHILE current_distance <= route_length LOOP
        -- Calculate KP value based on flow direction
        IF route_record.flow_direction = 'north_to_south' THEN
            kp_value := current_distance;
        ELSE
            kp_value := route_length - current_distance;
        END IF;
        
        -- Get point geometry at current distance
        point_geom := ST_LineInterpolatePoint(route_record.geom_albers, current_distance / route_length);
        
        -- Convert to WGS84 for lat/lon
        point_lon := ST_X(ST_Transform(point_geom, 4326));
        point_lat := ST_Y(ST_Transform(point_geom, 4326));
        
        -- Find NTS tile for this point
        SELECT nts_snrc INTO nts_tile
        FROM nts_grid_squares 
        WHERE ST_Contains(geom, point_geom)
        LIMIT 1;
        
        -- Insert sample point
        INSERT INTO pipeline_sample_points (
            project_id, route_id, kp_value, distance_from_start,
            longitude, latitude, geom_albers, nts_snrc
        ) VALUES (
            route_record.project_id, route_id_param, kp_value, current_distance,
            point_lon, point_lat, point_geom, nts_tile
        );
        
        -- Track NTS tiles used
        IF nts_tile IS NOT NULL AND NOT (nts_tile = ANY(used_tiles)) THEN
            used_tiles := array_append(used_tiles, nts_tile);
        END IF;
        
        -- Sample terrain data at this point
        -- Elevation
        elevation_value := sample_raster_at_point(point_lon, point_lat, 'elevation');
        IF elevation_value IS NOT NULL THEN
            elevation_count := elevation_count + 1;
        END IF;
        
        -- Slope
        slope_value := sample_raster_at_point(point_lon, point_lat, 'slope');
        IF slope_value IS NOT NULL THEN
            slope_count := slope_count + 1;
        END IF;
        
        -- Slope Aspect
        aspect_value := sample_raster_at_point(point_lon, point_lat, 'slope_aspect');
        IF aspect_value IS NOT NULL THEN
            aspect_count := aspect_count + 1;
        END IF;
        
        -- Insert terrain analysis result
        INSERT INTO pipeline_terrain_analysis (
            project_id, route_id, kp_value, longitude, latitude, nts_snrc,
            elevation_m, slope_degrees, slope_aspect_degrees
        ) VALUES (
            route_record.project_id, route_id_param, kp_value, 
            point_lon, point_lat, nts_tile,
            elevation_value, slope_value, aspect_value
        );
        
        points_created := points_created + 1;
        current_distance := current_distance + sample_interval_meters;
    END LOOP;
    
    tiles_used := array_length(used_tiles, 1);
    
    RAISE NOTICE 'Terrain analysis complete: % points, % NTS tiles, % elevation samples', 
                 points_created, tiles_used, elevation_count;
    
    -- Return results
    RETURN QUERY SELECT 
        TRUE,
        points_created,
        COALESCE(tiles_used, 0),
        elevation_count,
        slope_count,
        aspect_count,
        EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - start_time)),
        format('Terrain analysis completed: %s sample points created across %s NTS tiles. Elevation: %s samples, Slope: %s samples, Aspect: %s samples',
               points_created, COALESCE(tiles_used, 0), elevation_count, slope_count, aspect_count);
END;
$$ LANGUAGE plpgsql;

-- =====================================================================================
-- 4. HELPER FUNCTIONS FOR TERRAIN DATA RETRIEVAL
-- =====================================================================================

-- Function to get terrain analysis results for a route
CREATE OR REPLACE FUNCTION get_terrain_analysis_results(route_id_param INTEGER)
RETURNS TABLE(
    kp_value NUMERIC,
    longitude NUMERIC,
    latitude NUMERIC,
    elevation_m NUMERIC,
    slope_degrees NUMERIC,
    slope_aspect_degrees NUMERIC,
    nts_snrc VARCHAR(10)
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        ta.kp_value,
        ta.longitude,
        ta.latitude,
        ta.elevation_m,
        ta.slope_degrees,
        ta.slope_aspect_degrees,
        ta.nts_snrc
    FROM pipeline_terrain_analysis ta
    WHERE ta.route_id = route_id_param
    ORDER BY ta.kp_value;
END;
$$ LANGUAGE plpgsql;

-- Function to get terrain statistics for a route
CREATE OR REPLACE FUNCTION get_terrain_statistics(route_id_param INTEGER)
RETURNS TABLE(
    total_samples INTEGER,
    min_elevation NUMERIC,
    max_elevation NUMERIC,
    avg_elevation NUMERIC,
    min_slope NUMERIC,
    max_slope NUMERIC,
    avg_slope NUMERIC,
    elevation_range NUMERIC,
    steep_sections_count INTEGER
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        COUNT(*)::INTEGER as total_samples,
        MIN(elevation_m) as min_elevation,
        MAX(elevation_m) as max_elevation,
        ROUND(AVG(elevation_m)::NUMERIC, 2) as avg_elevation,
        MIN(slope_degrees) as min_slope,
        MAX(slope_degrees) as max_slope,
        ROUND(AVG(slope_degrees)::NUMERIC, 2) as avg_slope,
        (MAX(elevation_m) - MIN(elevation_m)) as elevation_range,
        COUNT(CASE WHEN slope_degrees > 15 THEN 1 END)::INTEGER as steep_sections_count
    FROM pipeline_terrain_analysis
    WHERE route_id = route_id_param
    AND elevation_m IS NOT NULL;
END;
$$ LANGUAGE plpgsql;

-- =====================================================================================
-- COMMENTS AND DOCUMENTATION
-- =====================================================================================
COMMENT ON FUNCTION run_terrain_sampling_analysis IS 'Sample elevation, slope, and slope aspect along a pipeline route using NTS catalog';
COMMENT ON FUNCTION get_terrain_analysis_results IS 'Retrieve terrain analysis results for a specific route';
COMMENT ON FUNCTION get_terrain_statistics IS 'Get statistical summary of terrain data for a route';

COMMENT ON TABLE pipeline_terrain_analysis IS 'Stores terrain analysis results (elevation, slope, aspect) for pipeline routes';
COMMENT ON TABLE pipeline_sample_points IS 'Lightweight sample points for terrain analysis (avoids heavy KP point generation)';

-- =====================================================================================
-- VERIFICATION
-- =====================================================================================
SELECT 'TERRAIN SAMPLING FUNCTIONS CREATED SUCCESSFULLY!' as status;
