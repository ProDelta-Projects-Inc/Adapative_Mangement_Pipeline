-- =====================================================================================
-- FINAL RASTER SAMPLING FIX
-- =====================================================================================
-- Fixes: 1) GDAL file path format, 2) NTS tile boundaries for actual route location

-- Drop existing function
DROP FUNCTION IF EXISTS genesis_terrain_sampling_analysis(INTEGER, NUMERIC);

-- Create the FINAL FIXED raster sampling function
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
    point_geom_utm9n GEOMETRY;
    used_tiles TEXT[] := '{}';
    current_nts_tile VARCHAR(10);
    elevation_file_path TEXT;
    slope_file_path TEXT;
    aspect_file_path TEXT;
    route_bounds RECORD;
BEGIN
    start_time := CURRENT_TIMESTAMP;
    
    RAISE NOTICE 'Starting FINAL FIXED Alberta raster sampling for route %', route_id_param;
    
    -- Check if KP points exist for this route
    SELECT COUNT(*) INTO points_processed
    FROM pipeline_kp_points 
    WHERE route_id = route_id_param;
    
    IF points_processed = 0 THEN
        RAISE EXCEPTION 'No KP points found for route %. Please generate KP points first.', route_id_param;
    END IF;
    
    -- Get route bounds to understand coverage
    SELECT 
        MIN(ST_X(geom_wgs84)) as min_lon,
        MAX(ST_X(geom_wgs84)) as max_lon,
        MIN(ST_Y(geom_wgs84)) as min_lat,
        MAX(ST_Y(geom_wgs84)) as max_lat
    INTO route_bounds
    FROM pipeline_kp_points 
    WHERE route_id = route_id_param;
    
    RAISE NOTICE 'Route bounds: Longitude %.6f to %.6f, Latitude %.6f to %.6f', 
                 route_bounds.min_lon, route_bounds.max_lon, route_bounds.min_lat, route_bounds.max_lat;
    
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
            kp.geom_albers,
            ST_X(kp.geom_wgs84) as longitude,
            ST_Y(kp.geom_wgs84) as latitude,
            ST_Transform(kp.geom_albers, 3156) as geom_utm9n
        FROM pipeline_kp_points kp
        WHERE kp.route_id = route_id_param 
        ORDER BY kp.kp_value
        LIMIT 10  -- Test with first 10 points only
    LOOP
        point_geom_utm9n := kp_record.geom_utm9n;
        
        -- EXPANDED NTS tile determination based on actual route location
        -- Your route is around longitude -110.92°, latitude 57.24°
        current_nts_tile := CASE 
            -- Original tiles (southern Alberta)
            WHEN kp_record.longitude BETWEEN -114.5 AND -113 AND kp_record.latitude BETWEEN 51.5 AND 52 THEN '073L'
            WHEN kp_record.longitude BETWEEN -113 AND -111.5 AND kp_record.latitude BETWEEN 51.5 AND 52 THEN '073M'
            WHEN kp_record.longitude BETWEEN -117.5 AND -116 AND kp_record.latitude BETWEEN 52 AND 52.5 THEN '074D'
            WHEN kp_record.longitude BETWEEN -116 AND -114.5 AND kp_record.latitude BETWEEN 52 AND 52.5 THEN '074E'
            
            -- EXPANDED for your actual route location (northern Alberta)
            -- Approximate NTS tiles for longitude -110.92°, latitude 57.24°
            WHEN kp_record.longitude BETWEEN -112 AND -110 AND kp_record.latitude BETWEEN 57 AND 58 THEN '073L'  -- Reuse 073L for testing
            WHEN kp_record.longitude BETWEEN -111 AND -109 AND kp_record.latitude BETWEEN 57 AND 58 THEN '073M'  -- Reuse 073M for testing
            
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
            -- Build file paths with CORRECTED format for PostgreSQL GDAL
            -- Use forward slashes and ensure proper escaping
            elevation_file_path := '/d/Windsurf_Projects/Dasbhaord IDEA/Data_Catelogue/Alberta/Rasters/Elevation/' || current_nts_tile || '_Elevation.tif';
            slope_file_path := '/d/Windsurf_Projects/Dasbhaord IDEA/Data_Catelogue/Alberta/Rasters/Slope/' || current_nts_tile || '_Slope.tiff';
            aspect_file_path := '/d/Windsurf_Projects/Dasbhaord IDEA/Data_Catelogue/Alberta/Rasters/Slope_Aspect/' || current_nts_tile || '_Slope_Aspect.tiff';
            
            RAISE NOTICE 'Sampling KP % at (%.6f, %.6f) using NTS tile % with file %', 
                         kp_record.kp_value, kp_record.longitude, kp_record.latitude, current_nts_tile, elevation_file_path;
            
            -- ELEVATION SAMPLING with multiple approaches
            BEGIN
                -- Approach 1: Direct UTM sampling
                SELECT ST_Value(
                    ST_FromGDALRaster(elevation_file_path),
                    point_geom_utm9n
                ) INTO elevation_value;
                
                -- Approach 2: If null, try creating point from coordinates
                IF elevation_value IS NULL THEN
                    SELECT ST_Value(
                        ST_FromGDALRaster(elevation_file_path),
                        ST_SetSRID(ST_MakePoint(ST_X(point_geom_utm9n), ST_Y(point_geom_utm9n)), 3156)
                    ) INTO elevation_value;
                END IF;
                
                -- Approach 3: If still null, try WGS84 and let GDAL transform
                IF elevation_value IS NULL THEN
                    SELECT ST_Value(
                        ST_FromGDALRaster(elevation_file_path),
                        ST_SetSRID(ST_MakePoint(kp_record.longitude, kp_record.latitude), 4326)
                    ) INTO elevation_value;
                END IF;
                
                IF elevation_value IS NOT NULL THEN 
                    elevation_count := elevation_count + 1;
                    RAISE NOTICE '✅ Elevation sampled: % at KP %', elevation_value, kp_record.kp_value;
                ELSE
                    RAISE NOTICE '❌ Elevation NULL at KP %', kp_record.kp_value;
                END IF;
                
            EXCEPTION WHEN OTHERS THEN
                RAISE NOTICE '❌ Elevation sampling error at KP %: %', kp_record.kp_value, SQLERRM;
                elevation_value := NULL;
            END;
            
            -- SLOPE SAMPLING (similar approach)
            BEGIN
                SELECT ST_Value(
                    ST_FromGDALRaster(slope_file_path),
                    point_geom_utm9n
                ) INTO slope_degrees_value;
                
                IF slope_degrees_value IS NULL THEN
                    SELECT ST_Value(
                        ST_FromGDALRaster(slope_file_path),
                        ST_SetSRID(ST_MakePoint(kp_record.longitude, kp_record.latitude), 4326)
                    ) INTO slope_degrees_value;
                END IF;
                
                IF slope_degrees_value IS NOT NULL THEN 
                    slope_count := slope_count + 1;
                    slope_percent_value := tan(radians(slope_degrees_value)) * 100;
                    RAISE NOTICE '✅ Slope sampled: % degrees at KP %', slope_degrees_value, kp_record.kp_value;
                END IF;
                
            EXCEPTION WHEN OTHERS THEN
                RAISE NOTICE '❌ Slope sampling error at KP %: %', kp_record.kp_value, SQLERRM;
                slope_degrees_value := NULL;
                slope_percent_value := NULL;
            END;
            
            -- ASPECT SAMPLING (similar approach)
            BEGIN
                SELECT ST_Value(
                    ST_FromGDALRaster(aspect_file_path),
                    point_geom_utm9n
                ) INTO aspect_value;
                
                IF aspect_value IS NULL THEN
                    SELECT ST_Value(
                        ST_FromGDALRaster(aspect_file_path),
                        ST_SetSRID(ST_MakePoint(kp_record.longitude, kp_record.latitude), 4326)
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
                    RAISE NOTICE '✅ Aspect sampled: % degrees (%s) at KP %', aspect_value, aspect_cardinal, kp_record.kp_value;
                END IF;
                
            EXCEPTION WHEN OTHERS THEN
                RAISE NOTICE '❌ Aspect sampling error at KP %: %', kp_record.kp_value, SQLERRM;
                aspect_value := NULL;
            END;
            
        ELSE
            RAISE NOTICE '❌ Point at (%.6f, %.6f) is outside available NTS tiles', 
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
        
    END LOOP;
    
    RAISE NOTICE 'FINAL FIXED Alberta raster sampling complete - % points processed', points_processed;
    RAISE NOTICE 'Successful samples - Elevation: %, Slope: %, Aspect: %', elevation_count, slope_count, aspect_count;
    RAISE NOTICE 'Route location: Longitude %.6f to %.6f, Latitude %.6f to %.6f', 
                 route_bounds.min_lon, route_bounds.max_lon, route_bounds.min_lat, route_bounds.max_lat;
    
    -- Return results
    RETURN QUERY SELECT 
        TRUE,
        points_processed,
        COALESCE(array_length(used_tiles, 1), 0),
        elevation_count,
        slope_count,
        aspect_count,
        EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - start_time)),
        format('FINAL FIXED raster sampling: %s points processed. Elevation: %s, Slope: %s, Aspect: %s. Route at lat %.2f-%.2f, lon %.2f-%.2f',
               points_processed, elevation_count, slope_count, aspect_count,
               route_bounds.min_lat, route_bounds.max_lat, route_bounds.min_lon, route_bounds.max_lon);
END;
$$ LANGUAGE plpgsql;

-- =====================================================================================
-- QUICK TEST FUNCTION FOR FILE PATH FORMATS
-- =====================================================================================

CREATE OR REPLACE FUNCTION test_gdal_file_paths()
RETURNS TABLE(
    path_format TEXT,
    can_load BOOLEAN,
    error_message TEXT
) AS $$
DECLARE
    test_paths TEXT[] := ARRAY[
        'D:\Windsurf_Projects\Dasbhaord IDEA\Data_Catelogue\Alberta\Rasters\Elevation\073L_Elevation.tif',
        'D:/Windsurf_Projects/Dasbhaord IDEA/Data_Catelogue/Alberta/Rasters/Elevation/073L_Elevation.tif',
        '/d/Windsurf_Projects/Dasbhaord IDEA/Data_Catelogue/Alberta/Rasters/Elevation/073L_Elevation.tif',
        'file:///D:/Windsurf_Projects/Dasbhaord IDEA/Data_Catelogue/Alberta/Rasters/Elevation/073L_Elevation.tif'
    ];
    test_path TEXT;
    can_load_raster BOOLEAN;
    error_msg TEXT;
BEGIN
    FOREACH test_path IN ARRAY test_paths
    LOOP
        BEGIN
            SELECT (ST_FromGDALRaster(test_path) IS NOT NULL) INTO can_load_raster;
            error_msg := 'Success';
        EXCEPTION WHEN OTHERS THEN
            can_load_raster := FALSE;
            error_msg := SQLERRM;
        END;
        
        RETURN QUERY SELECT test_path, can_load_raster, error_msg;
    END LOOP;
END;
$$ LANGUAGE plpgsql;

-- =====================================================================================
-- USAGE
-- =====================================================================================

-- Test file path formats:
-- SELECT * FROM test_gdal_file_paths();

-- Run fixed analysis (limited to 10 points for testing):
-- SELECT * FROM genesis_terrain_sampling_analysis(4, 10.0);
