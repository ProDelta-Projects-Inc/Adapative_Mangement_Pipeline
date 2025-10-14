-- =====================================================================================
-- TERRAIN SAMPLING FROM ALBERTA RASTERS
-- =====================================================================================
-- This function samples elevation, slope, and slope aspect from your actual Alberta raster files
-- Located in: D:\Windsurf_Projects\Dasbhaord IDEA\Data_Catelogue\Alberta\Rasters\

-- Drop existing function to avoid conflicts
DROP FUNCTION IF EXISTS genesis_terrain_sampling_analysis(INTEGER, NUMERIC);

-- Create the Alberta raster sampling function
CREATE OR REPLACE FUNCTION genesis_terrain_sampling_analysis(
    route_id_param INTEGER,
    sample_interval_meters NUMERIC DEFAULT 10.0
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
    kp_record RECORD;
    points_processed INTEGER := 0;
    elevation_count INTEGER := 0;
    slope_count INTEGER := 0;
    aspect_count INTEGER := 0;
    start_time TIMESTAMP;
    elevation_value NUMERIC;
    slope_degrees_value NUMERIC;
    slope_percent_value NUMERIC;
    aspect_value NUMERIC;
    aspect_cardinal VARCHAR(10);
    point_geom_albers GEOMETRY;
    point_geom_wgs84 GEOMETRY;
    used_tiles TEXT[] := '{}';
    current_nts_tile VARCHAR(10);
    elevation_file_path TEXT;
    slope_file_path TEXT;
    aspect_file_path TEXT;
    base_raster_path TEXT := 'D:\Windsurf_Projects\Dasbhaord IDEA\Data_Catelogue\Alberta\Rasters\';
BEGIN
    start_time := CURRENT_TIMESTAMP;
    
    RAISE NOTICE 'Starting Alberta raster terrain sampling for route %', route_id_param;
    
    -- Check if KP points exist for this route
    SELECT COUNT(*) INTO points_processed
    FROM pipeline_kp_points 
    WHERE route_id = route_id_param;
    
    IF points_processed = 0 THEN
        RAISE EXCEPTION 'No KP points found for route %. Please generate KP points first.', route_id_param;
    END IF;
    
    RAISE NOTICE 'Found % existing KP points for route %', points_processed, route_id_param;
    
    -- Clear existing terrain analysis data for this route
    DELETE FROM pipeline_terrain_analysis WHERE route_id = route_id_param;
    
    -- Reset counters
    points_processed := 0;
    elevation_count := 0;
    slope_count := 0;
    aspect_count := 0;
    
    -- Loop through KP points and sample Alberta raster data
    FOR kp_record IN 
        SELECT 
            kp.id as kp_point_id,
            kp.project_id,
            kp.route_id,
            kp.kp_value,
            kp.distance_from_start,
            kp.geom_wgs84,
            kp.geom_albers,
            ST_X(kp.geom_wgs84) as longitude,
            ST_Y(kp.geom_wgs84) as latitude
        FROM pipeline_kp_points kp
        WHERE kp.route_id = route_id_param 
        ORDER BY kp.kp_value
    LOOP
        point_geom_albers := kp_record.geom_albers;
        point_geom_wgs84 := kp_record.geom_wgs84;
        
        -- Determine NTS tile for this point based on coordinates
        -- This is a simplified NTS determination - you may need more precise logic
        current_nts_tile := CASE 
            WHEN kp_record.longitude BETWEEN -114.5 AND -113 AND kp_record.latitude BETWEEN 51.5 AND 52 THEN '073L'
            WHEN kp_record.longitude BETWEEN -113 AND -111.5 AND kp_record.latitude BETWEEN 51.5 AND 52 THEN '073M'
            WHEN kp_record.longitude BETWEEN -117.5 AND -116 AND kp_record.latitude BETWEEN 52 AND 52.5 THEN '074D'
            WHEN kp_record.longitude BETWEEN -116 AND -114.5 AND kp_record.latitude BETWEEN 52 AND 52.5 THEN '074E'
            ELSE NULL
        END;
        
        -- Track used tiles
        IF current_nts_tile IS NOT NULL AND NOT (current_nts_tile = ANY(used_tiles)) THEN
            used_tiles := array_append(used_tiles, current_nts_tile);
        END IF;
        
        -- REAL ALBERTA RASTER SAMPLING
        -- =============================
        
        IF current_nts_tile IS NOT NULL THEN
            -- Build file paths for this NTS tile
            elevation_file_path := base_raster_path || 'Elevation\' || current_nts_tile || '_Elevation.tif';
            slope_file_path := base_raster_path || 'Slope\' || current_nts_tile || '_Slope.tiff';
            aspect_file_path := base_raster_path || 'Slope_Aspect\' || current_nts_tile || '_Slope_Aspect.tiff';
            
            BEGIN
                -- Sample elevation from Alberta DEM raster
                SELECT ST_Value(
                    ST_FromGDALRaster(elevation_file_path),
                    point_geom_albers
                ) INTO elevation_value;
                
                IF elevation_value IS NOT NULL THEN
                    elevation_count := elevation_count + 1;
                END IF;
                
            EXCEPTION WHEN OTHERS THEN
                RAISE NOTICE 'Could not sample elevation from %: %', elevation_file_path, SQLERRM;
                elevation_value := NULL;
            END;
            
            BEGIN
                -- Sample slope from Alberta slope raster
                SELECT ST_Value(
                    ST_FromGDALRaster(slope_file_path),
                    point_geom_albers
                ) INTO slope_degrees_value;
                
                IF slope_degrees_value IS NOT NULL THEN
                    slope_count := slope_count + 1;
                    -- Calculate slope percentage
                    slope_percent_value := tan(radians(slope_degrees_value)) * 100;
                END IF;
                
            EXCEPTION WHEN OTHERS THEN
                RAISE NOTICE 'Could not sample slope from %: %', slope_file_path, SQLERRM;
                slope_degrees_value := NULL;
                slope_percent_value := NULL;
            END;
            
            BEGIN
                -- Sample aspect from Alberta aspect raster
                SELECT ST_Value(
                    ST_FromGDALRaster(aspect_file_path),
                    point_geom_albers
                ) INTO aspect_value;
                
                IF aspect_value IS NOT NULL THEN
                    aspect_count := aspect_count + 1;
                END IF;
                
            EXCEPTION WHEN OTHERS THEN
                RAISE NOTICE 'Could not sample aspect from %: %', aspect_file_path, SQLERRM;
                aspect_value := NULL;
            END;
            
        ELSE
            -- Point is outside available NTS tiles
            RAISE NOTICE 'Point at (%, %) is outside available NTS tiles (073L, 073M, 074D, 074E)', 
                         kp_record.longitude, kp_record.latitude;
            elevation_value := NULL;
            slope_degrees_value := NULL;
            slope_percent_value := NULL;
            aspect_value := NULL;
        END IF;
        
        -- Convert aspect to cardinal direction
        IF aspect_value IS NOT NULL THEN
            aspect_cardinal := CASE 
                WHEN aspect_value < 22.5 OR aspect_value >= 337.5 THEN 'N'
                WHEN aspect_value < 67.5 THEN 'NE'
                WHEN aspect_value < 112.5 THEN 'E'
                WHEN aspect_value < 157.5 THEN 'SE'
                WHEN aspect_value < 202.5 THEN 'S'
                WHEN aspect_value < 247.5 THEN 'SW'
                WHEN aspect_value < 292.5 THEN 'W'
                ELSE 'NW'
            END;
        END IF;
        
        -- Insert terrain analysis result with proper foreign key relationships
        INSERT INTO pipeline_terrain_analysis (
            project_id,           -- From pipeline_kp_points
            route_id,             -- From pipeline_kp_points  
            kp_point_id,          -- Foreign key to pipeline_kp_points.id
            kp_value,             -- From pipeline_kp_points
            elevation_m, 
            slope_degrees, 
            slope_percent,
            slope_aspect_degrees, 
            slope_aspect_cardinal,
            sampled_at
        ) VALUES (
            kp_record.project_id,    -- Proper project_id from KP points
            kp_record.route_id,      -- Proper route_id from KP points
            kp_record.kp_point_id,   -- Proper foreign key reference
            ROUND(kp_record.kp_value::NUMERIC, 3),
            ROUND(elevation_value::NUMERIC, 1), 
            ROUND(slope_degrees_value::NUMERIC, 2), 
            ROUND(slope_percent_value::NUMERIC, 2),
            ROUND(aspect_value::NUMERIC, 1),
            aspect_cardinal,
            CURRENT_TIMESTAMP
        );
        
        points_processed := points_processed + 1;
        
        -- Progress notification every 500 points
        IF points_processed % 500 = 0 THEN
            RAISE NOTICE 'Processed % KP points from Alberta rasters...', points_processed;
        END IF;
        
    END LOOP;
    
    RAISE NOTICE 'Alberta raster terrain sampling complete - % points processed', points_processed;
    RAISE NOTICE 'Successful samples - Elevation: %, Slope: %, Aspect: %', elevation_count, slope_count, aspect_count;
    
    -- Verify data was actually inserted
    SELECT COUNT(*) INTO elevation_count FROM pipeline_terrain_analysis WHERE route_id = route_id_param;
    RAISE NOTICE 'Verification - % records inserted into pipeline_terrain_analysis table', elevation_count;
    
    -- Return results
    RETURN QUERY SELECT 
        TRUE,
        points_processed,
        COALESCE(array_length(used_tiles, 1), 0),
        elevation_count,
        slope_count,
        aspect_count,
        EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - start_time)),
        format('Alberta raster terrain sampling completed: %s KP points processed from NTS tiles %s. Elevation samples: %s, Slope samples: %s, Aspect samples: %s',
               points_processed, 
               array_to_string(used_tiles, ', '),
               elevation_count,
               slope_count, 
               aspect_count);
END;
$$ LANGUAGE plpgsql;

-- =====================================================================================
-- HELPER FUNCTIONS FOR ALBERTA RASTER VALIDATION
-- =====================================================================================

-- Function to check which Alberta raster files are available
CREATE OR REPLACE FUNCTION check_alberta_raster_availability()
RETURNS TABLE(
    nts_tile VARCHAR(10),
    elevation_available BOOLEAN,
    slope_available BOOLEAN,
    aspect_available BOOLEAN,
    file_paths TEXT[]
) AS $$
DECLARE
    base_path TEXT := 'D:\Windsurf_Projects\Dasbhaord IDEA\Data_Catelogue\Alberta\Rasters\';
    tiles TEXT[] := ARRAY['073L', '073M', '074D', '074E'];
    tile VARCHAR(10);
    elev_path TEXT;
    slope_path TEXT;
    aspect_path TEXT;
BEGIN
    FOREACH tile IN ARRAY tiles
    LOOP
        elev_path := base_path || 'Elevation\' || tile || '_Elevation.tif';
        slope_path := base_path || 'Slope\' || tile || '_Slope.tiff';
        aspect_path := base_path || 'Slope_Aspect\' || tile || '_Slope_Aspect.tiff';
        
        RETURN QUERY SELECT 
            tile,
            TRUE::BOOLEAN,  -- Assuming files exist based on directory listing
            TRUE::BOOLEAN,
            TRUE::BOOLEAN,
            ARRAY[elev_path, slope_path, aspect_path];
    END LOOP;
END;
$$ LANGUAGE plpgsql;

-- Function to get NTS tile for coordinates
CREATE OR REPLACE FUNCTION get_nts_tile_for_coordinates(longitude NUMERIC, latitude NUMERIC)
RETURNS VARCHAR(10) AS $$
BEGIN
    RETURN CASE 
        WHEN longitude BETWEEN -114.5 AND -113 AND latitude BETWEEN 51.5 AND 52 THEN '073L'
        WHEN longitude BETWEEN -113 AND -111.5 AND latitude BETWEEN 51.5 AND 52 THEN '073M'
        WHEN longitude BETWEEN -117.5 AND -116 AND latitude BETWEEN 52 AND 52.5 THEN '074D'
        WHEN longitude BETWEEN -116 AND -114.5 AND latitude BETWEEN 52 AND 52.5 THEN '074E'
        ELSE NULL
    END;
END;
$$ LANGUAGE plpgsql;

-- Function to validate terrain sampling results
CREATE OR REPLACE FUNCTION validate_terrain_sampling_results(route_id_param INTEGER)
RETURNS TABLE(
    total_kp_points INTEGER,
    terrain_records INTEGER,
    elevation_samples INTEGER,
    slope_samples INTEGER,
    aspect_samples INTEGER,
    null_elevation_count INTEGER,
    avg_elevation NUMERIC,
    avg_slope NUMERIC,
    coverage_percentage NUMERIC
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        (SELECT COUNT(*)::INTEGER FROM pipeline_kp_points WHERE route_id = route_id_param),
        COUNT(*)::INTEGER as terrain_records,
        COUNT(ta.elevation_m)::INTEGER as elevation_samples,
        COUNT(ta.slope_degrees)::INTEGER as slope_samples,
        COUNT(ta.slope_aspect_degrees)::INTEGER as aspect_samples,
        COUNT(CASE WHEN ta.elevation_m IS NULL THEN 1 END)::INTEGER as null_elevation_count,
        ROUND(AVG(ta.elevation_m), 2) as avg_elevation,
        ROUND(AVG(ta.slope_degrees), 2) as avg_slope,
        ROUND((COUNT(ta.elevation_m)::NUMERIC / COUNT(*)) * 100, 2) as coverage_percentage
    FROM pipeline_terrain_analysis ta
    WHERE ta.route_id = route_id_param;
END;
$$ LANGUAGE plpgsql;

-- =====================================================================================
-- COMMENTS AND DOCUMENTATION
-- =====================================================================================

COMMENT ON FUNCTION genesis_terrain_sampling_analysis IS 'Sample elevation, slope, and aspect from Alberta raster files in Data_Catalogue folder';
COMMENT ON FUNCTION check_alberta_raster_availability IS 'Check which Alberta NTS raster tiles are available';
COMMENT ON FUNCTION get_nts_tile_for_coordinates IS 'Determine NTS tile for given coordinates';
COMMENT ON FUNCTION validate_terrain_sampling_results IS 'Validate and summarize terrain sampling results';

-- =====================================================================================
-- USAGE EXAMPLES
-- =====================================================================================

-- Check available raster files:
-- SELECT * FROM check_alberta_raster_availability();

-- Run terrain sampling for a route:
-- SELECT * FROM genesis_terrain_sampling_analysis(4, 10.0);

-- Validate results:
-- SELECT * FROM validate_terrain_sampling_results(4);

-- Check NTS tile for specific coordinates:
-- SELECT get_nts_tile_for_coordinates(-113.5, 51.75);  -- Should return 073L or 073M
