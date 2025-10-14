-- =====================================================================================
-- COORDINATE SYSTEM FIX FOR RASTER SAMPLING
-- =====================================================================================
-- KP Points: EPSG:3005 (BC Albers)
-- Rasters: EPSG:3156 (NAD83 CSRS UTM Zone 9N)
-- Solution: Transform KP points from 3005 to 3156 before sampling

-- Drop existing function
DROP FUNCTION IF EXISTS genesis_terrain_sampling_analysis(INTEGER, NUMERIC);

-- Create the COORDINATE-FIXED raster sampling function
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
    point_geom_utm9n GEOMETRY;  -- Transformed to EPSG:3156 (UTM Zone 9N)
    used_tiles TEXT[] := '{}';
    current_nts_tile VARCHAR(10);
    elevation_file_path TEXT;
    slope_file_path TEXT;
    aspect_file_path TEXT;
BEGIN
    start_time := CURRENT_TIMESTAMP;
    
    RAISE NOTICE 'Starting COORDINATE-FIXED Alberta raster sampling for route %', route_id_param;
    RAISE NOTICE 'Transforming KP points from EPSG:3005 (BC Albers) to EPSG:3156 (UTM Zone 9N)';
    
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
            kp.geom_albers,  -- This is BC Albers (EPSG:3005)
            ST_X(kp.geom_wgs84) as longitude,
            ST_Y(kp.geom_wgs84) as latitude,
            -- TRANSFORM from BC Albers (3005) to UTM Zone 9N (3156)
            ST_Transform(kp.geom_albers, 3156) as geom_utm9n
        FROM pipeline_kp_points kp
        WHERE kp.route_id = route_id_param 
        ORDER BY kp.kp_value
    LOOP
        -- Use the transformed geometry for raster sampling
        point_geom_utm9n := kp_record.geom_utm9n;
        
        -- Determine NTS tile for this point based on WGS84 coordinates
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
            -- Build file paths with forward slashes for PostgreSQL
            elevation_file_path := 'D:/Windsurf_Projects/Dasbhaord IDEA/Data_Catelogue/Alberta/Rasters/Elevation/' || current_nts_tile || '_Elevation.tif';
            slope_file_path := 'D:/Windsurf_Projects/Dasbhaord IDEA/Data_Catelogue/Alberta/Rasters/Slope/' || current_nts_tile || '_Slope.tiff';
            aspect_file_path := 'D:/Windsurf_Projects/Dasbhaord IDEA/Data_Catelogue/Alberta/Rasters/Slope_Aspect/' || current_nts_tile || '_Slope_Aspect.tiff';
            
            -- ELEVATION SAMPLING with transformed coordinates
            BEGIN
                SELECT ST_Value(
                    ST_FromGDALRaster(elevation_file_path),
                    point_geom_utm9n  -- Use UTM Zone 9N coordinates (EPSG:3156)
                ) INTO elevation_value;
                
                IF elevation_value IS NOT NULL THEN 
                    elevation_count := elevation_count + 1;
                END IF;
                
            EXCEPTION WHEN OTHERS THEN
                RAISE NOTICE 'Could not sample elevation from % at KP %: %', elevation_file_path, kp_record.kp_value, SQLERRM;
                elevation_value := NULL;
            END;
            
            -- SLOPE SAMPLING with transformed coordinates
            BEGIN
                SELECT ST_Value(
                    ST_FromGDALRaster(slope_file_path),
                    point_geom_utm9n  -- Use UTM Zone 9N coordinates (EPSG:3156)
                ) INTO slope_degrees_value;
                
                IF slope_degrees_value IS NOT NULL THEN 
                    slope_count := slope_count + 1;
                    slope_percent_value := tan(radians(slope_degrees_value)) * 100;
                END IF;
                
            EXCEPTION WHEN OTHERS THEN
                RAISE NOTICE 'Could not sample slope from % at KP %: %', slope_file_path, kp_record.kp_value, SQLERRM;
                slope_degrees_value := NULL;
                slope_percent_value := NULL;
            END;
            
            -- ASPECT SAMPLING with transformed coordinates
            BEGIN
                SELECT ST_Value(
                    ST_FromGDALRaster(aspect_file_path),
                    point_geom_utm9n  -- Use UTM Zone 9N coordinates (EPSG:3156)
                ) INTO aspect_value;
                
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
                RAISE NOTICE 'Could not sample aspect from % at KP %: %', aspect_file_path, kp_record.kp_value, SQLERRM;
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
        
        -- Progress notification every 500 points
        IF points_processed % 500 = 0 THEN
            RAISE NOTICE 'Processed % KP points - Elevation samples: %, Slope samples: %, Aspect samples: %', 
                         points_processed, elevation_count, slope_count, aspect_count;
        END IF;
        
    END LOOP;
    
    RAISE NOTICE 'COORDINATE-FIXED Alberta raster sampling complete - % points processed', points_processed;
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
        format('COORDINATE-FIXED Alberta raster sampling completed: %s KP points processed from NTS tiles %s. Transformed from EPSG:3005 to EPSG:3156. Elevation samples: %s, Slope samples: %s, Aspect samples: %s',
               points_processed, 
               array_to_string(used_tiles, ', '),
               elevation_count,
               slope_count, 
               aspect_count);
END;
$$ LANGUAGE plpgsql;

-- =====================================================================================
-- COORDINATE SYSTEM TEST FUNCTION
-- =====================================================================================

CREATE OR REPLACE FUNCTION test_coordinate_transformation(route_id_param INTEGER DEFAULT 4)
RETURNS TABLE(
    kp_value NUMERIC,
    longitude NUMERIC,
    latitude NUMERIC,
    bc_albers_x NUMERIC,
    bc_albers_y NUMERIC,
    utm9n_x NUMERIC,
    utm9n_y NUMERIC,
    nts_tile VARCHAR(10),
    coordinate_check TEXT
) AS $$
DECLARE
    kp_record RECORD;
    test_nts_tile VARCHAR(10);
BEGIN
    -- Get first KP point and show coordinate transformation
    FOR kp_record IN
        SELECT 
            kp.kp_value,
            ST_X(kp.geom_wgs84) as longitude,
            ST_Y(kp.geom_wgs84) as latitude,
            ST_X(kp.geom_albers) as bc_albers_x,
            ST_Y(kp.geom_albers) as bc_albers_y,
            ST_X(ST_Transform(kp.geom_albers, 3156)) as utm9n_x,
            ST_Y(ST_Transform(kp.geom_albers, 3156)) as utm9n_y
        FROM pipeline_kp_points kp
        WHERE kp.route_id = route_id_param 
        ORDER BY kp.kp_value 
        LIMIT 3
    LOOP
        -- Determine NTS tile
        test_nts_tile := CASE 
            WHEN kp_record.longitude BETWEEN -114.5 AND -113 AND kp_record.latitude BETWEEN 51.5 AND 52 THEN '073L'
            WHEN kp_record.longitude BETWEEN -113 AND -111.5 AND kp_record.latitude BETWEEN 51.5 AND 52 THEN '073M'
            WHEN kp_record.longitude BETWEEN -117.5 AND -116 AND kp_record.latitude BETWEEN 52 AND 52.5 THEN '074D'
            WHEN kp_record.longitude BETWEEN -116 AND -114.5 AND kp_record.latitude BETWEEN 52 AND 52.5 THEN '074E'
            ELSE 'UNKNOWN'
        END;
        
        RETURN QUERY SELECT 
            kp_record.kp_value,
            kp_record.longitude,
            kp_record.latitude,
            kp_record.bc_albers_x,
            kp_record.bc_albers_y,
            kp_record.utm9n_x,
            kp_record.utm9n_y,
            test_nts_tile,
            'BC_Albers_3005_to_UTM9N_3156'::TEXT;
    END LOOP;
END;
$$ LANGUAGE plpgsql;

-- =====================================================================================
-- USAGE EXAMPLES
-- =====================================================================================

-- Test coordinate transformation:
-- SELECT * FROM test_coordinate_transformation(4);

-- Run coordinate-fixed analysis:
-- SELECT * FROM genesis_terrain_sampling_analysis(4, 10.0);

-- Check results:
-- SELECT COUNT(*), COUNT(elevation_m), AVG(elevation_m) FROM pipeline_terrain_analysis WHERE route_id = 4;
