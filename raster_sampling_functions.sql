-- =====================================================================================
-- RASTER SAMPLING FUNCTIONS FOR PIPELINE ANALYSIS
-- =====================================================================================
-- PostGIS functions for automated raster discovery and sampling based on NTS squares

-- =====================================================================================
-- 1. FUNCTION: Find NTS sheets that intersect with a route
-- =====================================================================================
CREATE OR REPLACE FUNCTION find_route_nts_intersections(
    p_project_id INTEGER,
    p_route_id INTEGER
) RETURNS TABLE (
    nts_sheet VARCHAR(10),
    intersection_length_km NUMERIC,
    intersection_geom GEOMETRY
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        nts.nts_sheet,
        ST_Length(ST_Transform(ST_Intersection(pr.geom, nts.geom), 3156)) / 1000.0 as intersection_length_km,
        ST_Intersection(pr.geom, nts.geom) as intersection_geom
    FROM pipeline_routes pr
    CROSS JOIN nts_grid_squares nts
    WHERE pr.project_id = p_project_id 
      AND pr.id = p_route_id
      AND ST_Intersects(pr.geom, nts.geom);
END;
$$ LANGUAGE plpgsql;

-- =====================================================================================
-- 2. FUNCTION: Populate route-NTS intersections table
-- =====================================================================================
CREATE OR REPLACE FUNCTION populate_route_nts_intersections(
    p_project_id INTEGER,
    p_route_id INTEGER DEFAULT NULL
) RETURNS INTEGER AS $$
DECLARE
    route_record RECORD;
    intersection_record RECORD;
    inserted_count INTEGER := 0;
BEGIN
    -- Loop through routes (all routes if p_route_id is NULL, specific route otherwise)
    FOR route_record IN 
        SELECT id, project_id 
        FROM pipeline_routes 
        WHERE project_id = p_project_id 
          AND (p_route_id IS NULL OR id = p_route_id)
    LOOP
        -- Find intersections for this route
        FOR intersection_record IN 
            SELECT * FROM find_route_nts_intersections(route_record.project_id, route_record.id)
        LOOP
            -- Insert intersection record
            INSERT INTO route_nts_intersections (
                project_id, route_id, nts_sheet, 
                intersection_geom, intersection_length_km
            ) VALUES (
                route_record.project_id, route_record.id, intersection_record.nts_sheet,
                intersection_record.intersection_geom, intersection_record.intersection_length_km
            ) ON CONFLICT (route_id, nts_sheet) DO UPDATE SET
                intersection_geom = EXCLUDED.intersection_geom,
                intersection_length_km = EXCLUDED.intersection_length_km;
            
            inserted_count := inserted_count + 1;
        END LOOP;
    END LOOP;
    
    RETURN inserted_count;
END;
$$ LANGUAGE plpgsql;

-- =====================================================================================
-- 3. FUNCTION: Get required rasters for a route
-- =====================================================================================
CREATE OR REPLACE FUNCTION get_required_rasters_for_route(
    p_route_id INTEGER,
    p_dataset_types TEXT[] DEFAULT NULL  -- Array of dataset names, NULL for all
) RETURNS TABLE (
    nts_sheet VARCHAR(10),
    dataset_name VARCHAR(50),
    file_path TEXT,
    is_available BOOLEAN,
    dataset_description TEXT
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        rni.nts_sheet,
        rdt.dataset_name,
        rc.file_path,
        rc.is_available,
        rdt.description as dataset_description
    FROM route_nts_intersections rni
    JOIN raster_catalog rc ON rni.nts_sheet = rc.nts_sheet
    JOIN raster_dataset_types rdt ON rc.dataset_type_id = rdt.id
    WHERE rni.route_id = p_route_id
      AND (p_dataset_types IS NULL OR rdt.dataset_name = ANY(p_dataset_types))
      AND rc.is_available = TRUE
    ORDER BY rni.nts_sheet, rdt.dataset_name;
END;
$$ LANGUAGE plpgsql;

-- =====================================================================================
-- 4. FUNCTION: Sample raster value at a point
-- =====================================================================================
CREATE OR REPLACE FUNCTION sample_raster_at_point(
    p_longitude NUMERIC,
    p_latitude NUMERIC,
    p_dataset_name VARCHAR(50),
    p_sample_method VARCHAR(20) DEFAULT 'bilinear'
) RETURNS NUMERIC AS $$
DECLARE
    point_geom GEOMETRY;
    nts_sheet_val VARCHAR(10);
    raster_path TEXT;
    sampled_value NUMERIC;
BEGIN
    -- Create point geometry
    point_geom := ST_SetSRID(ST_MakePoint(p_longitude, p_latitude), 4326);
    
    -- Find which NTS sheet contains this point
    SELECT nts_sheet INTO nts_sheet_val
    FROM nts_grid_squares 
    WHERE ST_Contains(geom, point_geom)
    LIMIT 1;
    
    IF nts_sheet_val IS NULL THEN
        RAISE NOTICE 'Point (%, %) not found in any NTS sheet', p_longitude, p_latitude;
        RETURN NULL;
    END IF;
    
    -- Get raster file path for this NTS sheet and dataset
    SELECT rc.file_path INTO raster_path
    FROM raster_catalog rc
    JOIN raster_dataset_types rdt ON rc.dataset_type_id = rdt.id
    WHERE rc.nts_sheet = nts_sheet_val 
      AND rdt.dataset_name = p_dataset_name
      AND rc.is_available = TRUE;
    
    IF raster_path IS NULL THEN
        RAISE NOTICE 'No available raster found for NTS sheet % and dataset %', nts_sheet_val, p_dataset_name;
        RETURN NULL;
    END IF;
    
    -- TODO: Implement actual raster sampling using PostGIS raster functions
    -- This would require loading rasters into PostGIS or using external tools
    -- For now, return a placeholder
    RAISE NOTICE 'Would sample raster % at point (%, %) using method %', raster_path, p_longitude, p_latitude, p_sample_method;
    
    -- Placeholder return - replace with actual raster sampling
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

-- =====================================================================================
-- 5. FUNCTION: Batch sample rasters for all KP points on a route
-- =====================================================================================
CREATE OR REPLACE FUNCTION batch_sample_route_rasters(
    p_route_id INTEGER,
    p_dataset_names TEXT[] DEFAULT ARRAY['elevation', 'slope', 'ndvi'],
    p_sample_method VARCHAR(20) DEFAULT 'bilinear',
    p_use_cache BOOLEAN DEFAULT TRUE
) RETURNS TABLE (
    kp_point_id INTEGER,
    kp_value NUMERIC,
    dataset_name VARCHAR(50),
    sampled_value NUMERIC,
    nts_sheet VARCHAR(10),
    from_cache BOOLEAN
) AS $$
DECLARE
    kp_record RECORD;
    dataset_name TEXT;
    cached_value NUMERIC;
    new_value NUMERIC;
    dataset_type_id_val INTEGER;
BEGIN
    -- Loop through all KP points for this route
    FOR kp_record IN 
        SELECT id, kp_value, 
               ST_X(ST_Transform(geom_albers, 4326)) as longitude,
               ST_Y(ST_Transform(geom_albers, 4326)) as latitude
        FROM pipeline_kp_points 
        WHERE route_id = p_route_id
        ORDER BY kp_value
    LOOP
        -- Loop through requested datasets
        FOREACH dataset_name IN ARRAY p_dataset_names
        LOOP
            -- Get dataset type ID
            SELECT id INTO dataset_type_id_val 
            FROM raster_dataset_types 
            WHERE dataset_name = dataset_name;
            
            IF dataset_type_id_val IS NULL THEN
                RAISE NOTICE 'Dataset type % not found', dataset_name;
                CONTINUE;
            END IF;
            
            -- Check cache first if enabled
            cached_value := NULL;
            IF p_use_cache THEN
                SELECT sampled_value INTO cached_value
                FROM raster_sample_cache
                WHERE kp_point_id = kp_record.id 
                  AND dataset_type_id = dataset_type_id_val;
            END IF;
            
            IF cached_value IS NOT NULL THEN
                -- Return cached value
                kp_point_id := kp_record.id;
                kp_value := kp_record.kp_value;
                sampled_value := cached_value;
                nts_sheet := NULL; -- Could be retrieved from cache if needed
                from_cache := TRUE;
                RETURN NEXT;
            ELSE
                -- Sample new value
                new_value := sample_raster_at_point(
                    kp_record.longitude, 
                    kp_record.latitude, 
                    dataset_name, 
                    p_sample_method
                );
                
                -- Cache the result
                IF new_value IS NOT NULL THEN
                    INSERT INTO raster_sample_cache (
                        kp_point_id, dataset_type_id, nts_sheet, 
                        sampled_value, sample_method
                    ) VALUES (
                        kp_record.id, dataset_type_id_val, 
                        'TBD', -- NTS sheet would be determined in sample_raster_at_point
                        new_value, p_sample_method
                    ) ON CONFLICT (kp_point_id, dataset_type_id) DO UPDATE SET
                        sampled_value = EXCLUDED.sampled_value,
                        sample_timestamp = NOW();
                END IF;
                
                -- Return new value
                kp_point_id := kp_record.id;
                kp_value := kp_record.kp_value;
                sampled_value := new_value;
                nts_sheet := 'TBD';
                from_cache := FALSE;
                RETURN NEXT;
            END IF;
        END LOOP;
    END LOOP;
END;
$$ LANGUAGE plpgsql;

-- =====================================================================================
-- 6. FUNCTION: Verify raster file availability
-- =====================================================================================
CREATE OR REPLACE FUNCTION verify_raster_availability() 
RETURNS TABLE (
    nts_sheet VARCHAR(10),
    dataset_name VARCHAR(50),
    file_path TEXT,
    is_available BOOLEAN,
    last_verified TIMESTAMP
) AS $$
BEGIN
    -- This function would check if raster files actually exist
    -- Implementation depends on your file system setup
    
    RETURN QUERY
    SELECT 
        rc.nts_sheet,
        rdt.dataset_name,
        rc.file_path,
        rc.is_available,
        rc.last_verified
    FROM raster_catalog rc
    JOIN raster_dataset_types rdt ON rc.dataset_type_id = rdt.id
    ORDER BY rc.nts_sheet, rdt.dataset_name;
END;
$$ LANGUAGE plpgsql;

-- =====================================================================================
-- EXAMPLE USAGE QUERIES
-- =====================================================================================

-- Example 1: Find NTS sheets for a route
-- SELECT * FROM find_route_nts_intersections(1, 1);

-- Example 2: Populate intersections for all routes in a project
-- SELECT populate_route_nts_intersections(1);

-- Example 3: Get required rasters for elevation and vegetation analysis
-- SELECT * FROM get_required_rasters_for_route(1, ARRAY['elevation', 'ndvi', 'canopy_height']);

-- Example 4: Sample multiple datasets for a route
-- SELECT * FROM batch_sample_route_rasters(1, ARRAY['elevation', 'slope', 'ndvi']);

COMMENT ON FUNCTION find_route_nts_intersections IS 'Find NTS sheets that intersect with a pipeline route';
COMMENT ON FUNCTION populate_route_nts_intersections IS 'Populate the route_nts_intersections table for efficient lookups';
COMMENT ON FUNCTION get_required_rasters_for_route IS 'Get list of raster files needed for a specific route';
COMMENT ON FUNCTION sample_raster_at_point IS 'Sample a raster value at a specific coordinate point';
COMMENT ON FUNCTION batch_sample_route_rasters IS 'Batch sample multiple raster datasets for all KP points on a route';
COMMENT ON FUNCTION verify_raster_availability IS 'Check if raster files are available and accessible';
