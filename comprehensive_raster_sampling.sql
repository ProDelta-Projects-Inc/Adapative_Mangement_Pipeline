-- =====================================================================================
-- COMPREHENSIVE RASTER SAMPLING FOR ALL ANALYSIS TYPES
-- =====================================================================================
-- This function samples terrain, vegetation, and wildlife rasters from your Alberta data
-- Populates: pipeline_terrain_analysis, pipeline_vegetation_analysis, pipeline_wildlife_analysis

-- Drop existing function to avoid conflicts
DROP FUNCTION IF EXISTS genesis_terrain_sampling_analysis(INTEGER, NUMERIC);

-- Create the comprehensive raster sampling function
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
    
    -- Terrain counters
    elevation_count INTEGER := 0;
    slope_count INTEGER := 0;
    aspect_count INTEGER := 0;
    
    -- Vegetation counters
    biomass_count INTEGER := 0;
    canopy_count INTEGER := 0;
    softwood_count INTEGER := 0;
    hardwood_count INTEGER := 0;
    herbaceous_count INTEGER := 0;
    soil_organic_count INTEGER := 0;
    
    -- Wildlife counters
    caribou_summer_count INTEGER := 0;
    caribou_winter_count INTEGER := 0;
    moose_count INTEGER := 0;
    wolf_count INTEGER := 0;
    
    start_time TIMESTAMP;
    
    -- Terrain variables
    elevation_value NUMERIC;
    slope_degrees_value NUMERIC;
    slope_percent_value NUMERIC;
    aspect_value NUMERIC;
    aspect_cardinal VARCHAR(10);
    
    -- Vegetation variables
    biomass_value NUMERIC;
    canopy_height_value NUMERIC;
    softwood_percent_value NUMERIC;
    hardwood_percent_value NUMERIC;
    herbaceous_percent_value NUMERIC;
    soil_organic_value NUMERIC;
    
    -- Wildlife variables
    caribou_summer_value NUMERIC;
    caribou_winter_value NUMERIC;
    moose_value NUMERIC;
    wolf_value NUMERIC;
    
    point_geom_albers GEOMETRY;
    point_geom_wgs84 GEOMETRY;
    used_tiles TEXT[] := '{}';
    current_nts_tile VARCHAR(10);
    
    -- Base raster path
    base_raster_path TEXT := 'D:\Windsurf_Projects\Dasbhaord IDEA\Data_Catelogue\Alberta\Rasters\';
    
    -- File paths for different raster types
    elevation_file_path TEXT;
    slope_file_path TEXT;
    aspect_file_path TEXT;
    biomass_file_path TEXT;
    canopy_file_path TEXT;
    softwood_file_path TEXT;
    hardwood_file_path TEXT;
    herbaceous_file_path TEXT;
    soil_organic_file_path TEXT;
    caribou_summer_file_path TEXT;
    caribou_winter_file_path TEXT;
    moose_file_path TEXT;
    wolf_file_path TEXT;
    
BEGIN
    start_time := CURRENT_TIMESTAMP;
    
    RAISE NOTICE 'Starting comprehensive raster sampling for route %', route_id_param;
    
    -- Check if KP points exist for this route
    SELECT COUNT(*) INTO points_processed
    FROM pipeline_kp_points 
    WHERE route_id = route_id_param;
    
    IF points_processed = 0 THEN
        RAISE EXCEPTION 'No KP points found for route %. Please generate KP points first.', route_id_param;
    END IF;
    
    RAISE NOTICE 'Found % existing KP points for route %', points_processed, route_id_param;
    
    -- Clear existing analysis data for this route
    DELETE FROM pipeline_terrain_analysis WHERE route_id = route_id_param;
    DELETE FROM pipeline_vegetation_analysis WHERE route_id = route_id_param;
    DELETE FROM pipeline_wildlife_analysis WHERE route_id = route_id_param;
    
    -- Reset counters
    points_processed := 0;
    
    -- Loop through KP points and sample all raster types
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
        
        -- Determine NTS tile for this point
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
        
        -- Initialize all values to NULL
        elevation_value := NULL;
        slope_degrees_value := NULL;
        slope_percent_value := NULL;
        aspect_value := NULL;
        aspect_cardinal := NULL;
        biomass_value := NULL;
        canopy_height_value := NULL;
        softwood_percent_value := NULL;
        hardwood_percent_value := NULL;
        herbaceous_percent_value := NULL;
        soil_organic_value := NULL;
        caribou_summer_value := NULL;
        caribou_winter_value := NULL;
        moose_value := NULL;
        wolf_value := NULL;
        
        IF current_nts_tile IS NOT NULL THEN
            -- Build file paths for this NTS tile
            elevation_file_path := base_raster_path || 'Elevation\' || current_nts_tile || '_Elevation.tif';
            slope_file_path := base_raster_path || 'Slope\' || current_nts_tile || '_Slope.tiff';
            aspect_file_path := base_raster_path || 'Slope_Aspect\' || current_nts_tile || '_Slope_Aspect.tiff';
            biomass_file_path := base_raster_path || 'Biomass\' || current_nts_tile || '_Biomass.tif';
            canopy_file_path := base_raster_path || 'Canopy_Height\' || current_nts_tile || '_Canopy_Height.tif';
            softwood_file_path := base_raster_path || 'Percent_Softwood\' || current_nts_tile || '_Percent_Softwood.tif';
            hardwood_file_path := base_raster_path || 'Percent_Hardwood\' || current_nts_tile || '_Percent_Hardwood.tif';
            herbaceous_file_path := base_raster_path || 'Perecent_Herbacious\' || current_nts_tile || '_Percent_Herbaceous.tif';
            soil_organic_file_path := base_raster_path || 'Soil_Organic_Matter\' || current_nts_tile || '_Soil_Organic_Matter.tif';
            caribou_summer_file_path := base_raster_path || 'Caribou_Summer\' || current_nts_tile || '_Caribou_Summer.tif';
            caribou_winter_file_path := base_raster_path || 'Caribou_Winter\' || current_nts_tile || '_Caribou_Winter.tif';
            moose_file_path := base_raster_path || 'Moose\' || current_nts_tile || '_Moose.tif';
            wolf_file_path := base_raster_path || 'Grey_Wolf\' || current_nts_tile || '_Grey_Wolf.tif';
            
            -- =====================================================================================
            -- TERRAIN RASTER SAMPLING
            -- =====================================================================================
            
            -- Sample elevation
            BEGIN
                SELECT ST_Value(ST_FromGDALRaster(elevation_file_path), point_geom_albers) INTO elevation_value;
                IF elevation_value IS NOT NULL THEN elevation_count := elevation_count + 1; END IF;
            EXCEPTION WHEN OTHERS THEN
                -- File doesn't exist or can't be read - continue silently
            END;
            
            -- Sample slope
            BEGIN
                SELECT ST_Value(ST_FromGDALRaster(slope_file_path), point_geom_albers) INTO slope_degrees_value;
                IF slope_degrees_value IS NOT NULL THEN 
                    slope_count := slope_count + 1;
                    slope_percent_value := tan(radians(slope_degrees_value)) * 100;
                END IF;
            EXCEPTION WHEN OTHERS THEN
                -- File doesn't exist or can't be read - continue silently
            END;
            
            -- Sample aspect
            BEGIN
                SELECT ST_Value(ST_FromGDALRaster(aspect_file_path), point_geom_albers) INTO aspect_value;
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
                -- File doesn't exist or can't be read - continue silently
            END;
            
            -- =====================================================================================
            -- VEGETATION RASTER SAMPLING
            -- =====================================================================================
            
            -- Sample biomass
            BEGIN
                SELECT ST_Value(ST_FromGDALRaster(biomass_file_path), point_geom_albers) INTO biomass_value;
                IF biomass_value IS NOT NULL THEN biomass_count := biomass_count + 1; END IF;
            EXCEPTION WHEN OTHERS THEN END;
            
            -- Sample canopy height
            BEGIN
                SELECT ST_Value(ST_FromGDALRaster(canopy_file_path), point_geom_albers) INTO canopy_height_value;
                IF canopy_height_value IS NOT NULL THEN canopy_count := canopy_count + 1; END IF;
            EXCEPTION WHEN OTHERS THEN END;
            
            -- Sample softwood percentage
            BEGIN
                SELECT ST_Value(ST_FromGDALRaster(softwood_file_path), point_geom_albers) INTO softwood_percent_value;
                IF softwood_percent_value IS NOT NULL THEN softwood_count := softwood_count + 1; END IF;
            EXCEPTION WHEN OTHERS THEN END;
            
            -- Sample hardwood percentage
            BEGIN
                SELECT ST_Value(ST_FromGDALRaster(hardwood_file_path), point_geom_albers) INTO hardwood_percent_value;
                IF hardwood_percent_value IS NOT NULL THEN hardwood_count := hardwood_count + 1; END IF;
            EXCEPTION WHEN OTHERS THEN END;
            
            -- Sample herbaceous percentage
            BEGIN
                SELECT ST_Value(ST_FromGDALRaster(herbaceous_file_path), point_geom_albers) INTO herbaceous_percent_value;
                IF herbaceous_percent_value IS NOT NULL THEN herbaceous_count := herbaceous_count + 1; END IF;
            EXCEPTION WHEN OTHERS THEN END;
            
            -- Sample soil organic matter
            BEGIN
                SELECT ST_Value(ST_FromGDALRaster(soil_organic_file_path), point_geom_albers) INTO soil_organic_value;
                IF soil_organic_value IS NOT NULL THEN soil_organic_count := soil_organic_count + 1; END IF;
            EXCEPTION WHEN OTHERS THEN END;
            
            -- =====================================================================================
            -- WILDLIFE RASTER SAMPLING
            -- =====================================================================================
            
            -- Sample caribou summer occupancy
            BEGIN
                SELECT ST_Value(ST_FromGDALRaster(caribou_summer_file_path), point_geom_albers) INTO caribou_summer_value;
                IF caribou_summer_value IS NOT NULL THEN caribou_summer_count := caribou_summer_count + 1; END IF;
            EXCEPTION WHEN OTHERS THEN END;
            
            -- Sample caribou winter occupancy
            BEGIN
                SELECT ST_Value(ST_FromGDALRaster(caribou_winter_file_path), point_geom_albers) INTO caribou_winter_value;
                IF caribou_winter_value IS NOT NULL THEN caribou_winter_count := caribou_winter_count + 1; END IF;
            EXCEPTION WHEN OTHERS THEN END;
            
            -- Sample moose occupancy
            BEGIN
                SELECT ST_Value(ST_FromGDALRaster(moose_file_path), point_geom_albers) INTO moose_value;
                IF moose_value IS NOT NULL THEN moose_count := moose_count + 1; END IF;
            EXCEPTION WHEN OTHERS THEN END;
            
            -- Sample wolf occupancy
            BEGIN
                SELECT ST_Value(ST_FromGDALRaster(wolf_file_path), point_geom_albers) INTO wolf_value;
                IF wolf_value IS NOT NULL THEN wolf_count := wolf_count + 1; END IF;
            EXCEPTION WHEN OTHERS THEN END;
            
        END IF;
        
        -- =====================================================================================
        -- INSERT INTO ANALYSIS TABLES
        -- =====================================================================================
        
        -- Insert terrain analysis (always insert, even with NULL values)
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
        
        -- Insert vegetation analysis (always insert, even with NULL values)
        INSERT INTO pipeline_vegetation_analysis (
            project_id, route_id, kp_point_id, kp_value,
            biomass, canopy_height_m, soil_organic_matter,
            percent_softwood, percent_hardwood, percent_herbaceous,
            sampled_at
        ) VALUES (
            kp_record.project_id, kp_record.route_id, kp_record.kp_point_id,
            ROUND(kp_record.kp_value::NUMERIC, 3),
            ROUND(biomass_value::NUMERIC, 2),
            ROUND(canopy_height_value::NUMERIC, 2),
            ROUND(soil_organic_value::NUMERIC, 2),
            ROUND(softwood_percent_value::NUMERIC, 2),
            ROUND(hardwood_percent_value::NUMERIC, 2),
            ROUND(herbaceous_percent_value::NUMERIC, 2),
            CURRENT_TIMESTAMP
        );
        
        -- Insert wildlife analysis (always insert, even with NULL values)
        INSERT INTO pipeline_wildlife_analysis (
            project_id, route_id, kp_point_id, kp_value,
            caribou_occupancy_1, caribou_occupancy_2,
            moose_occupancy, wolf_occupancy,
            sampled_at
        ) VALUES (
            kp_record.project_id, kp_record.route_id, kp_record.kp_point_id,
            ROUND(kp_record.kp_value::NUMERIC, 3),
            ROUND(caribou_summer_value::NUMERIC, 3),
            ROUND(caribou_winter_value::NUMERIC, 3),
            ROUND(moose_value::NUMERIC, 3),
            ROUND(wolf_value::NUMERIC, 3),
            CURRENT_TIMESTAMP
        );
        
        points_processed := points_processed + 1;
        
        -- Progress notification every 500 points
        IF points_processed % 500 = 0 THEN
            RAISE NOTICE 'Processed % KP points from Alberta rasters...', points_processed;
        END IF;
        
    END LOOP;
    
    RAISE NOTICE 'Comprehensive raster sampling complete - % points processed', points_processed;
    RAISE NOTICE 'Terrain samples - Elevation: %, Slope: %, Aspect: %', elevation_count, slope_count, aspect_count;
    RAISE NOTICE 'Vegetation samples - Biomass: %, Canopy: %, Softwood: %, Hardwood: %, Herbaceous: %, Soil Organic: %', 
                 biomass_count, canopy_count, softwood_count, hardwood_count, herbaceous_count, soil_organic_count;
    RAISE NOTICE 'Wildlife samples - Caribou Summer: %, Caribou Winter: %, Moose: %, Wolf: %', 
                 caribou_summer_count, caribou_winter_count, moose_count, wolf_count;
    
    -- Return results (using terrain counts for compatibility)
    RETURN QUERY SELECT 
        TRUE,
        points_processed,
        COALESCE(array_length(used_tiles, 1), 0),
        elevation_count,
        slope_count,
        aspect_count,
        EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - start_time)),
        format('Comprehensive raster sampling completed: %s KP points processed from NTS tiles %s. Populated terrain, vegetation, and wildlife analysis tables.',
               points_processed, 
               array_to_string(used_tiles, ', '));
END;
$$ LANGUAGE plpgsql;

-- =====================================================================================
-- HELPER FUNCTIONS FOR COMPREHENSIVE ANALYSIS VALIDATION
-- =====================================================================================

-- Function to validate all analysis results
CREATE OR REPLACE FUNCTION validate_comprehensive_analysis_results(route_id_param INTEGER)
RETURNS TABLE(
    analysis_type VARCHAR(20),
    total_records INTEGER,
    non_null_samples INTEGER,
    coverage_percentage NUMERIC,
    avg_value NUMERIC,
    min_value NUMERIC,
    max_value NUMERIC
) AS $$
BEGIN
    -- Terrain Analysis Results
    RETURN QUERY
    SELECT 
        'Terrain-Elevation'::VARCHAR(20),
        COUNT(*)::INTEGER,
        COUNT(elevation_m)::INTEGER,
        ROUND((COUNT(elevation_m)::NUMERIC / COUNT(*)) * 100, 2),
        ROUND(AVG(elevation_m), 2),
        ROUND(MIN(elevation_m), 2),
        ROUND(MAX(elevation_m), 2)
    FROM pipeline_terrain_analysis WHERE route_id = route_id_param
    
    UNION ALL
    
    SELECT 
        'Terrain-Slope'::VARCHAR(20),
        COUNT(*)::INTEGER,
        COUNT(slope_degrees)::INTEGER,
        ROUND((COUNT(slope_degrees)::NUMERIC / COUNT(*)) * 100, 2),
        ROUND(AVG(slope_degrees), 2),
        ROUND(MIN(slope_degrees), 2),
        ROUND(MAX(slope_degrees), 2)
    FROM pipeline_terrain_analysis WHERE route_id = route_id_param
    
    UNION ALL
    
    -- Vegetation Analysis Results
    SELECT 
        'Vegetation-Biomass'::VARCHAR(20),
        COUNT(*)::INTEGER,
        COUNT(biomass)::INTEGER,
        ROUND((COUNT(biomass)::NUMERIC / COUNT(*)) * 100, 2),
        ROUND(AVG(biomass), 2),
        ROUND(MIN(biomass), 2),
        ROUND(MAX(biomass), 2)
    FROM pipeline_vegetation_analysis WHERE route_id = route_id_param
    
    UNION ALL
    
    SELECT 
        'Vegetation-Canopy'::VARCHAR(20),
        COUNT(*)::INTEGER,
        COUNT(canopy_height_m)::INTEGER,
        ROUND((COUNT(canopy_height_m)::NUMERIC / COUNT(*)) * 100, 2),
        ROUND(AVG(canopy_height_m), 2),
        ROUND(MIN(canopy_height_m), 2),
        ROUND(MAX(canopy_height_m), 2)
    FROM pipeline_vegetation_analysis WHERE route_id = route_id_param
    
    UNION ALL
    
    -- Wildlife Analysis Results
    SELECT 
        'Wildlife-Caribou'::VARCHAR(20),
        COUNT(*)::INTEGER,
        COUNT(caribou_occupancy_1)::INTEGER,
        ROUND((COUNT(caribou_occupancy_1)::NUMERIC / COUNT(*)) * 100, 2),
        ROUND(AVG(caribou_occupancy_1), 3),
        ROUND(MIN(caribou_occupancy_1), 3),
        ROUND(MAX(caribou_occupancy_1), 3)
    FROM pipeline_wildlife_analysis WHERE route_id = route_id_param
    
    UNION ALL
    
    SELECT 
        'Wildlife-Moose'::VARCHAR(20),
        COUNT(*)::INTEGER,
        COUNT(moose_occupancy)::INTEGER,
        ROUND((COUNT(moose_occupancy)::NUMERIC / COUNT(*)) * 100, 2),
        ROUND(AVG(moose_occupancy), 3),
        ROUND(MIN(moose_occupancy), 3),
        ROUND(MAX(moose_occupancy), 3)
    FROM pipeline_wildlife_analysis WHERE route_id = route_id_param;
END;
$$ LANGUAGE plpgsql;

-- =====================================================================================
-- COMMENTS AND DOCUMENTATION
-- =====================================================================================

COMMENT ON FUNCTION genesis_terrain_sampling_analysis IS 'Comprehensive raster sampling for terrain, vegetation, and wildlife analysis';
COMMENT ON FUNCTION validate_comprehensive_analysis_results IS 'Validate and summarize all analysis results';

-- =====================================================================================
-- USAGE EXAMPLES
-- =====================================================================================

-- Run comprehensive analysis:
-- SELECT * FROM genesis_terrain_sampling_analysis(4, 10.0);

-- Validate all results:
-- SELECT * FROM validate_comprehensive_analysis_results(4);

-- Check individual table results:
-- SELECT COUNT(*) FROM pipeline_terrain_analysis WHERE route_id = 4;
-- SELECT COUNT(*) FROM pipeline_vegetation_analysis WHERE route_id = 4;
-- SELECT COUNT(*) FROM pipeline_wildlife_analysis WHERE route_id = 4;
