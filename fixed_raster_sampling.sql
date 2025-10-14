-- =====================================================================================
-- FIXED RASTER SAMPLING FOR ALBERTA DATA
-- =====================================================================================
-- Fixes coordinate system mismatch and file path issues

-- Drop existing function
DROP FUNCTION IF EXISTS genesis_terrain_sampling_analysis(INTEGER, NUMERIC);

-- Create the FIXED raster sampling function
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
    point_geom_bc_albers GEOMETRY;  -- Use BC Albers (EPSG:3005)
    point_geom_wgs84 GEOMETRY;
    used_tiles TEXT[] := '{}';
    current_nts_tile VARCHAR(10);
    elevation_file_path TEXT;
    slope_file_path TEXT;
    aspect_file_path TEXT;
BEGIN
    start_time := CURRENT_TIMESTAMP;
    
    RAISE NOTICE 'Starting FIXED Alberta raster sampling for route %', route_id_param;
    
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
    DELETE FROM pipeline_vegetation_analysis WHERE route_id = route_id_param;
    DELETE FROM pipeline_wildlife_analysis WHERE route_id = route_id_param;
    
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
            kp.geom_albers,  -- This is actually BC Albers (EPSG:3005)
            ST_X(kp.geom_wgs84) as longitude,
            ST_Y(kp.geom_wgs84) as latitude
        FROM pipeline_kp_points kp
        WHERE kp.route_id = route_id_param 
        ORDER BY kp.kp_value
    LOOP
        point_geom_bc_albers := kp_record.geom_albers;  -- BC Albers EPSG:3005
        point_geom_wgs84 := kp_record.geom_wgs84;
        
        -- Determine NTS tile for this point based on coordinates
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
        
        -- Initialize values
        elevation_value := NULL;
        slope_degrees_value := NULL;
        slope_percent_value := NULL;
        aspect_value := NULL;
        aspect_cardinal := NULL;
        
        IF current_nts_tile IS NOT NULL THEN
            -- Build file paths with proper escaping for PostgreSQL
            elevation_file_path := 'D:/Windsurf_Projects/Dasbhaord IDEA/Data_Catelogue/Alberta/Rasters/Elevation/' || current_nts_tile || '_Elevation.tif';
            slope_file_path := 'D:/Windsurf_Projects/Dasbhaord IDEA/Data_Catelogue/Alberta/Rasters/Slope/' || current_nts_tile || '_Slope.tiff';
            aspect_file_path := 'D:/Windsurf_Projects/Dasbhaord IDEA/Data_Catelogue/Alberta/Rasters/Slope_Aspect/' || current_nts_tile || '_Slope_Aspect.tiff';
            
            -- ELEVATION SAMPLING
            BEGIN
                -- Transform BC Albers point to match raster coordinate system if needed
                -- First try with BC Albers coordinates
                SELECT ST_Value(
                    ST_FromGDALRaster(elevation_file_path),
                    point_geom_bc_albers
                ) INTO elevation_value;
                
                -- If that fails, try transforming to WGS84 and let GDAL handle it
                IF elevation_value IS NULL THEN
                    SELECT ST_Value(
                        ST_FromGDALRaster(elevation_file_path),
                        point_geom_wgs84
                    ) INTO elevation_value;
                END IF;
                
                IF elevation_value IS NOT NULL THEN 
                    elevation_count := elevation_count + 1;
                    RAISE NOTICE 'Sampled elevation: % at KP %', elevation_value, kp_record.kp_value;
                END IF;
                
            EXCEPTION WHEN OTHERS THEN
                RAISE NOTICE 'Could not sample elevation from %: %', elevation_file_path, SQLERRM;
                elevation_value := NULL;
            END;
            
            -- SLOPE SAMPLING
            BEGIN
                SELECT ST_Value(
                    ST_FromGDALRaster(slope_file_path),
                    point_geom_bc_albers
                ) INTO slope_degrees_value;
                
                -- Try WGS84 if BC Albers fails
                IF slope_degrees_value IS NULL THEN
                    SELECT ST_Value(
                        ST_FromGDALRaster(slope_file_path),
                        point_geom_wgs84
                    ) INTO slope_degrees_value;
                END IF;
                
                IF slope_degrees_value IS NOT NULL THEN 
                    slope_count := slope_count + 1;
                    slope_percent_value := tan(radians(slope_degrees_value)) * 100;
                END IF;
                
            EXCEPTION WHEN OTHERS THEN
                RAISE NOTICE 'Could not sample slope from %: %', slope_file_path, SQLERRM;
                slope_degrees_value := NULL;
                slope_percent_value := NULL;
            END;
            
            -- ASPECT SAMPLING
            BEGIN
                SELECT ST_Value(
                    ST_FromGDALRaster(aspect_file_path),
                    point_geom_bc_albers
                ) INTO aspect_value;
                
                -- Try WGS84 if BC Albers fails
                IF aspect_value IS NULL THEN
                    SELECT ST_Value(
                        ST_FromGDALRaster(aspect_file_path),
                        point_geom_wgs84
                    ) INTO aspect_value;
                END IF;
                
                IF aspect_value IS NOT NULL THEN 
                    aspect_count := aspect_count + 1;
                    -- Convert aspect to cardinal direction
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
                
            EXCEPTION WHEN OTHERS THEN
                RAISE NOTICE 'Could not sample aspect from %: %', aspect_file_path, SQLERRM;
                aspect_value := NULL;
            END;
            
        ELSE
            -- Point is outside available NTS tiles
            RAISE NOTICE 'Point at (%, %) is outside available NTS tiles', 
                         kp_record.longitude, kp_record.latitude;
        END IF;
        
        -- Insert terrain analysis result
        INSERT INTO pipeline_terrain_analysis (
            project_id, route_id, kp_point_id, kp_value,
            elevation_m, slope_degrees, slope_percent,
            slope_aspect_degrees, slope_aspect_cardinal,
            sampled_at
        ) VALUES (
            kp_record.project_id, kp_record.route_id, kp_record.kp_point_id,
            ROUND(kp_record.kp_value::NUMERIC, 3),
            ROUND(elevation_value::NUMERIC, 1), 
            ROUND(slope_degrees_value::NUMERIC, 2), 
            ROUND(slope_percent_value::NUMERIC, 2),
            ROUND(aspect_value::NUMERIC, 1),
            aspect_cardinal,
            CURRENT_TIMESTAMP
        );
        
        -- Insert vegetation analysis (NULL values for now)
        INSERT INTO pipeline_vegetation_analysis (
            project_id, route_id, kp_point_id, kp_value,
            sampled_at
        ) VALUES (
            kp_record.project_id, kp_record.route_id, kp_record.kp_point_id,
            ROUND(kp_record.kp_value::NUMERIC, 3),
            CURRENT_TIMESTAMP
        );
        
        -- Insert wildlife analysis (NULL values for now)
        INSERT INTO pipeline_wildlife_analysis (
            project_id, route_id, kp_point_id, kp_value,
            sampled_at
        ) VALUES (
            kp_record.project_id, kp_record.route_id, kp_record.kp_point_id,
            ROUND(kp_record.kp_value::NUMERIC, 3),
            CURRENT_TIMESTAMP
        );
        
        points_processed := points_processed + 1;
        
        -- Progress notification every 100 points for debugging
        IF points_processed % 100 = 0 THEN
            RAISE NOTICE 'Processed % KP points - Elevation samples: %, Slope samples: %, Aspect samples: %', 
                         points_processed, elevation_count, slope_count, aspect_count;
        END IF;
        
    END LOOP;
    
    RAISE NOTICE 'FIXED Alberta raster sampling complete - % points processed', points_processed;
    RAISE NOTICE 'Successful samples - Elevation: %, Slope: %, Aspect: %', elevation_count, slope_count, aspect_count;
    
    -- Return results
    RETURN QUERY SELECT 
        TRUE,
        points_processed,
        COALESCE(array_length(used_tiles, 1), 0),
        elevation_count,
        slope_count,
        aspect_count,
        EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - start_time)),
        format('FIXED Alberta raster sampling completed: %s KP points processed from NTS tiles %s. Elevation samples: %s, Slope samples: %s, Aspect samples: %s',
               points_processed, 
               array_to_string(used_tiles, ', '),
               elevation_count,
               slope_count, 
               aspect_count);
END;
$$ LANGUAGE plpgsql;

-- =====================================================================================
-- QUICK TEST FUNCTION
-- =====================================================================================

CREATE OR REPLACE FUNCTION test_single_point_sampling(route_id_param INTEGER DEFAULT 4)
RETURNS TABLE(
    kp_value NUMERIC,
    longitude NUMERIC,
    latitude NUMERIC,
    nts_tile VARCHAR(10),
    elevation_sampled NUMERIC,
    file_path TEXT,
    coordinate_system TEXT
) AS $$
DECLARE
    kp_record RECORD;
    test_elevation NUMERIC;
    test_nts_tile VARCHAR(10);
    test_file_path TEXT;
BEGIN
    -- Get first KP point
    SELECT 
        kp.kp_value,
        ST_X(kp.geom_wgs84) as longitude,
        ST_Y(kp.geom_wgs84) as latitude,
        kp.geom_albers,
        kp.geom_wgs84
    INTO kp_record
    FROM pipeline_kp_points kp
    WHERE kp.route_id = route_id_param 
    ORDER BY kp.kp_value 
    LIMIT 1;
    
    -- Determine NTS tile
    test_nts_tile := CASE 
        WHEN kp_record.longitude BETWEEN -114.5 AND -113 AND kp_record.latitude BETWEEN 51.5 AND 52 THEN '073L'
        WHEN kp_record.longitude BETWEEN -113 AND -111.5 AND kp_record.latitude BETWEEN 51.5 AND 52 THEN '073M'
        WHEN kp_record.longitude BETWEEN -117.5 AND -116 AND kp_record.latitude BETWEEN 52 AND 52.5 THEN '074D'
        WHEN kp_record.longitude BETWEEN -116 AND -114.5 AND kp_record.latitude BETWEEN 52 AND 52.5 THEN '074E'
        ELSE 'UNKNOWN'
    END;
    
    -- Build file path
    test_file_path := 'D:/Windsurf_Projects/Dasbhaord IDEA/Data_Catelogue/Alberta/Rasters/Elevation/' || test_nts_tile || '_Elevation.tif';
    
    -- Try sampling with BC Albers
    BEGIN
        SELECT ST_Value(
            ST_FromGDALRaster(test_file_path),
            kp_record.geom_albers
        ) INTO test_elevation;
    EXCEPTION WHEN OTHERS THEN
        test_elevation := NULL;
    END;
    
    RETURN QUERY SELECT 
        kp_record.kp_value,
        kp_record.longitude,
        kp_record.latitude,
        test_nts_tile,
        test_elevation,
        test_file_path,
        'BC_Albers_EPSG_3005'::TEXT;
END;
$$ LANGUAGE plpgsql;

-- =====================================================================================
-- USAGE
-- =====================================================================================

-- Test single point first:
-- SELECT * FROM test_single_point_sampling(4);

-- Run full analysis:
-- SELECT * FROM genesis_terrain_sampling_analysis(4, 10.0);
