-- PostGIS Spatial Analysis Functions
-- Replicates existing CSV analysis workflow in database
-- Based on final_complete_analysis.py and other analysis scripts

-- =============================================================================
-- COST ANALYSIS FUNCTIONS
-- =============================================================================

-- Function to calculate complete cost breakdown for a route
CREATE OR REPLACE FUNCTION calculate_route_cost_breakdown(route_option_param VARCHAR)
RETURNS TABLE(
    route_option VARCHAR,
    total_segments INTEGER,
    dry_land_cost NUMERIC,
    hdb_cost NUMERIC,
    hdd_cost NUMERIC,
    low_lying_cost NUMERIC,
    terrain_cost NUMERIC,
    forestry_cost NUMERIC,
    total_cost NUMERIC,
    cost_breakdown JSONB
) AS $$
DECLARE
    route_data RECORD;
    cost_data JSONB;
BEGIN
    -- Initialize cost tracking
    dry_land_cost := 0;
    hdb_cost := 0;
    hdd_cost := 0;
    low_lying_cost := 0;
    terrain_cost := 0;
    forestry_cost := 0;
    total_segments := 0;
    
    -- Get route data
    SELECT COUNT(*) INTO total_segments
    FROM pipeline_kp_data 
    WHERE route_option = route_option_param;
    
    -- Calculate construction type costs
    SELECT 
        COALESCE(SUM(CASE WHEN construction_type = 'Dry Land' THEN construction_type_cost ELSE 0 END), 0),
        COALESCE(SUM(CASE WHEN construction_type = 'HDB' THEN hdb_cost_est ELSE 0 END), 0),
        COALESCE(SUM(CASE WHEN construction_type = 'HDD' THEN hdd_cost_est ELSE 0 END), 0),
        COALESCE(SUM(CASE WHEN construction_type = 'Low Lying' THEN construction_type_cost ELSE 0 END), 0),
        COALESCE(SUM(terrain_cost_est), 0),
        COALESCE(SUM(forestry_cost), 0)
    INTO dry_land_cost, hdb_cost, hdd_cost, low_lying_cost, terrain_cost, forestry_cost
    FROM pipeline_kp_data 
    WHERE route_option = route_option_param;
    
    -- Calculate total cost
    total_cost := dry_land_cost + hdb_cost + hdd_cost + low_lying_cost + terrain_cost + forestry_cost;
    
    -- Create cost breakdown JSON
    cost_data := jsonb_build_object(
        'dry_land', dry_land_cost,
        'hdb', hdb_cost,
        'hdd', hdd_cost,
        'low_lying', low_lying_cost,
        'terrain', terrain_cost,
        'forestry', forestry_cost,
        'total', total_cost,
        'percentages', CASE 
            WHEN total_cost > 0 THEN jsonb_build_object(
                'dry_land', ROUND((dry_land_cost / total_cost * 100)::NUMERIC, 1),
                'hdb', ROUND((hdb_cost / total_cost * 100)::NUMERIC, 1),
                'hdd', ROUND((hdd_cost / total_cost * 100)::NUMERIC, 1),
                'low_lying', ROUND((low_lying_cost / total_cost * 100)::NUMERIC, 1),
                'terrain', ROUND((terrain_cost / total_cost * 100)::NUMERIC, 1),
                'forestry', ROUND((forestry_cost / total_cost * 100)::NUMERIC, 1)
            )
            ELSE jsonb_build_object()
        END
    );
    
    RETURN QUERY SELECT 
        route_option_param,
        total_segments,
        dry_land_cost,
        hdb_cost,
        hdd_cost,
        low_lying_cost,
        terrain_cost,
        forestry_cost,
        total_cost,
        cost_data;
END;
$$ LANGUAGE plpgsql;

-- Function to get radar chart data for all routes
CREATE OR REPLACE FUNCTION get_radar_chart_data()
RETURNS JSONB AS $$
DECLARE
    result JSONB := '{}';
    route_record RECORD;
    route_costs RECORD;
BEGIN
    -- Process each route option
    FOR route_record IN 
        SELECT DISTINCT route_option 
        FROM pipeline_kp_data 
        WHERE route_option IS NOT NULL
    LOOP
        -- Get cost breakdown for this route
        SELECT * INTO route_costs 
        FROM calculate_route_cost_breakdown(route_record.route_option) 
        LIMIT 1;
        
        -- Add to result JSON
        result := result || jsonb_build_object(
            route_record.route_option,
            jsonb_build_array(
                (route_costs.cost_breakdown->'percentages'->>'dry_land')::NUMERIC,
                (route_costs.cost_breakdown->'percentages'->>'hdb')::NUMERIC,
                (route_costs.cost_breakdown->'percentages'->>'hdd')::NUMERIC,
                (route_costs.cost_breakdown->'percentages'->>'low_lying')::NUMERIC,
                (route_costs.cost_breakdown->'percentages'->>'terrain')::NUMERIC,
                (route_costs.cost_breakdown->'percentages'->>'forestry')::NUMERIC
            )
        );
    END LOOP;
    
    RETURN result;
END;
$$ LANGUAGE plpgsql;

-- =============================================================================
-- RISK ANALYSIS FUNCTIONS
-- =============================================================================

-- Function to calculate risk statistics for a route
CREATE OR REPLACE FUNCTION calculate_route_risk_analysis(route_option_param VARCHAR)
RETURNS TABLE(
    route_option VARCHAR,
    total_segments INTEGER,
    high_risk_segments INTEGER,
    medium_risk_segments INTEGER,
    low_risk_segments INTEGER,
    avg_slope_risk NUMERIC,
    avg_mitigation_risk NUMERIC,
    avg_overall_risk NUMERIC,
    risk_distribution JSONB
) AS $$
DECLARE
    risk_data JSONB;
BEGIN
    -- Get basic counts
    SELECT COUNT(*) INTO total_segments
    FROM pipeline_kp_data 
    WHERE route_option = route_option_param;
    
    -- Calculate risk segment counts
    SELECT 
        COUNT(CASE WHEN overall_risk_class ILIKE '%high%' THEN 1 END),
        COUNT(CASE WHEN overall_risk_class ILIKE '%medium%' OR overall_risk_class ILIKE '%moderate%' THEN 1 END),
        COUNT(CASE WHEN overall_risk_class ILIKE '%low%' THEN 1 END),
        AVG(slope_risk),
        AVG(mitigation_risk),
        AVG(risk_rating)
    INTO high_risk_segments, medium_risk_segments, low_risk_segments, 
         avg_slope_risk, avg_mitigation_risk, avg_overall_risk
    FROM pipeline_kp_data 
    WHERE route_option = route_option_param;
    
    -- Create risk distribution JSON
    risk_data := jsonb_build_object(
        'high_risk', high_risk_segments,
        'medium_risk', medium_risk_segments,
        'low_risk', low_risk_segments,
        'percentages', CASE 
            WHEN total_segments > 0 THEN jsonb_build_object(
                'high_risk', ROUND((high_risk_segments::NUMERIC / total_segments * 100), 1),
                'medium_risk', ROUND((medium_risk_segments::NUMERIC / total_segments * 100), 1),
                'low_risk', ROUND((low_risk_segments::NUMERIC / total_segments * 100), 1)
            )
            ELSE jsonb_build_object()
        END
    );
    
    RETURN QUERY SELECT 
        route_option_param,
        total_segments,
        high_risk_segments,
        medium_risk_segments,
        low_risk_segments,
        ROUND(avg_slope_risk, 2),
        ROUND(avg_mitigation_risk, 2),
        ROUND(avg_overall_risk, 2),
        risk_data;
END;
$$ LANGUAGE plpgsql;

-- =============================================================================
-- ENVIRONMENTAL ANALYSIS FUNCTIONS
-- =============================================================================

-- Function to calculate wildlife occupancy statistics
CREATE OR REPLACE FUNCTION calculate_wildlife_occupancy_stats(route_option_param VARCHAR)
RETURNS TABLE(
    route_option VARCHAR,
    avg_wolf_occupancy NUMERIC,
    avg_moose_occupancy NUMERIC,
    avg_caribou_occupancy NUMERIC,
    avg_bear_occupancy NUMERIC,
    avg_warbler_occupancy NUMERIC,
    avg_barn_swallow_occupancy NUMERIC,
    wildlife_summary JSONB
) AS $$
DECLARE
    wildlife_data JSONB;
BEGIN
    -- Calculate wildlife occupancy averages
    SELECT 
        AVG(wolf_occ),
        AVG(moose_occu),
        AVG(caribou_occupan),
        AVG(grizz_bear_occupancy),
        AVG(warbler_occupancy),
        AVG(barn_swall_occupancy)
    INTO avg_wolf_occupancy, avg_moose_occupancy, avg_caribou_occupancy,
         avg_bear_occupancy, avg_warbler_occupancy, avg_barn_swallow_occupancy
    FROM pipeline_kp_data 
    WHERE route_option = route_option_param
    AND (wolf_occ IS NOT NULL OR moose_occu IS NOT NULL OR caribou_occupan IS NOT NULL 
         OR grizz_bear_occupancy IS NOT NULL OR warbler_occupancy IS NOT NULL 
         OR barn_swall_occupancy IS NOT NULL);
    
    -- Create wildlife summary JSON
    wildlife_data := jsonb_build_object(
        'wolf', ROUND(COALESCE(avg_wolf_occupancy, 0), 3),
        'moose', ROUND(COALESCE(avg_moose_occupancy, 0), 3),
        'caribou', ROUND(COALESCE(avg_caribou_occupancy, 0), 3),
        'grizzly_bear', ROUND(COALESCE(avg_bear_occupancy, 0), 3),
        'warbler', ROUND(COALESCE(avg_warbler_occupancy, 0), 3),
        'barn_swallow', ROUND(COALESCE(avg_barn_swallow_occupancy, 0), 3)
    );
    
    RETURN QUERY SELECT 
        route_option_param,
        ROUND(COALESCE(avg_wolf_occupancy, 0), 3),
        ROUND(COALESCE(avg_moose_occupancy, 0), 3),
        ROUND(COALESCE(avg_caribou_occupancy, 0), 3),
        ROUND(COALESCE(avg_bear_occupancy, 0), 3),
        ROUND(COALESCE(avg_warbler_occupancy, 0), 3),
        ROUND(COALESCE(avg_barn_swallow_occupancy, 0), 3),
        wildlife_data;
END;
$$ LANGUAGE plpgsql;

-- Function to calculate terrain statistics
CREATE OR REPLACE FUNCTION calculate_terrain_stats(route_option_param VARCHAR)
RETURNS TABLE(
    route_option VARCHAR,
    min_elevation NUMERIC,
    max_elevation NUMERIC,
    avg_elevation NUMERIC,
    min_slope NUMERIC,
    max_slope NUMERIC,
    avg_slope NUMERIC,
    terrain_summary JSONB
) AS $$
DECLARE
    terrain_data JSONB;
BEGIN
    -- Calculate terrain statistics
    SELECT 
        MIN(elevation_m),
        MAX(elevation_m),
        AVG(elevation_m),
        MIN(slope_angle_degrees),
        MAX(slope_angle_degrees),
        AVG(slope_angle_degrees)
    INTO min_elevation, max_elevation, avg_elevation,
         min_slope, max_slope, avg_slope
    FROM pipeline_kp_data 
    WHERE route_option = route_option_param
    AND (elevation_m IS NOT NULL OR slope_angle_degrees IS NOT NULL);
    
    -- Create terrain summary JSON
    terrain_data := jsonb_build_object(
        'elevation', jsonb_build_object(
            'min', ROUND(COALESCE(min_elevation, 0), 2),
            'max', ROUND(COALESCE(max_elevation, 0), 2),
            'avg', ROUND(COALESCE(avg_elevation, 0), 2),
            'range', ROUND(COALESCE(max_elevation - min_elevation, 0), 2)
        ),
        'slope', jsonb_build_object(
            'min', ROUND(COALESCE(min_slope, 0), 2),
            'max', ROUND(COALESCE(max_slope, 0), 2),
            'avg', ROUND(COALESCE(avg_slope, 0), 2),
            'range', ROUND(COALESCE(max_slope - min_slope, 0), 2)
        )
    );
    
    RETURN QUERY SELECT 
        route_option_param,
        ROUND(COALESCE(min_elevation, 0), 2),
        ROUND(COALESCE(max_elevation, 0), 2),
        ROUND(COALESCE(avg_elevation, 0), 2),
        ROUND(COALESCE(min_slope, 0), 2),
        ROUND(COALESCE(max_slope, 0), 2),
        ROUND(COALESCE(avg_slope, 0), 2),
        terrain_data;
END;
$$ LANGUAGE plpgsql;

-- =============================================================================
-- COMPREHENSIVE ROUTE COMPARISON FUNCTION
-- =============================================================================

-- Function to get complete route comparison data
CREATE OR REPLACE FUNCTION get_complete_route_comparison()
RETURNS JSONB AS $$
DECLARE
    result JSONB := '{}';
    route_record RECORD;
    cost_data RECORD;
    risk_data RECORD;
    wildlife_data RECORD;
    terrain_data RECORD;
    route_summary JSONB;
BEGIN
    -- Process each route option
    FOR route_record IN 
        SELECT DISTINCT route_option 
        FROM pipeline_kp_data 
        WHERE route_option IS NOT NULL
        ORDER BY route_option
    LOOP
        -- Get all analysis data for this route
        SELECT * INTO cost_data 
        FROM calculate_route_cost_breakdown(route_record.route_option) 
        LIMIT 1;
        
        SELECT * INTO risk_data 
        FROM calculate_route_risk_analysis(route_record.route_option) 
        LIMIT 1;
        
        SELECT * INTO wildlife_data 
        FROM calculate_wildlife_occupancy_stats(route_record.route_option) 
        LIMIT 1;
        
        SELECT * INTO terrain_data 
        FROM calculate_terrain_stats(route_record.route_option) 
        LIMIT 1;
        
        -- Combine all data into route summary
        route_summary := jsonb_build_object(
            'route_option', route_record.route_option,
            'total_segments', cost_data.total_segments,
            'costs', cost_data.cost_breakdown,
            'risks', risk_data.risk_distribution,
            'wildlife', wildlife_data.wildlife_summary,
            'terrain', terrain_data.terrain_summary,
            'summary_stats', jsonb_build_object(
                'total_cost', cost_data.total_cost,
                'avg_risk_rating', risk_data.avg_overall_risk,
                'high_risk_percentage', (risk_data.risk_distribution->'percentages'->>'high_risk')::NUMERIC
            )
        );
        
        -- Add to result
        result := result || jsonb_build_object(route_record.route_option, route_summary);
    END LOOP;
    
    RETURN result;
END;
$$ LANGUAGE plpgsql;

-- =============================================================================
-- SPATIAL ANALYSIS FUNCTIONS
-- =============================================================================

-- Function to calculate route length and spatial metrics
CREATE OR REPLACE FUNCTION calculate_route_spatial_metrics(route_option_param VARCHAR)
RETURNS TABLE(
    route_option VARCHAR,
    total_length_km NUMERIC,
    total_segments INTEGER,
    avg_segment_spacing NUMERIC,
    bounding_box JSONB,
    spatial_summary JSONB
) AS $$
DECLARE
    bbox GEOMETRY;
    spatial_data JSONB;
BEGIN
    -- Get route geometry and calculate metrics
    SELECT 
        COUNT(*),
        ST_Distance_Sphere(
            ST_MakePoint(MIN(x_coord), MIN(y_coord)),
            ST_MakePoint(MAX(x_coord), MAX(y_coord))
        ) / 1000.0, -- Convert to km
        ST_Envelope(ST_Collect(geom))
    INTO total_segments, total_length_km, bbox
    FROM pipeline_kp_data 
    WHERE route_option = route_option_param
    AND geom IS NOT NULL;
    
    -- Calculate average segment spacing
    avg_segment_spacing := CASE 
        WHEN total_segments > 1 THEN total_length_km / (total_segments - 1)
        ELSE 0 
    END;
    
    -- Create bounding box JSON
    IF bbox IS NOT NULL THEN
        spatial_data := jsonb_build_object(
            'bbox', jsonb_build_object(
                'min_x', ST_XMin(bbox),
                'min_y', ST_YMin(bbox),
                'max_x', ST_XMax(bbox),
                'max_y', ST_YMax(bbox)
            ),
            'center', jsonb_build_object(
                'x', (ST_XMin(bbox) + ST_XMax(bbox)) / 2,
                'y', (ST_YMin(bbox) + ST_YMax(bbox)) / 2
            )
        );
    ELSE
        spatial_data := jsonb_build_object();
    END IF;
    
    RETURN QUERY SELECT 
        route_option_param,
        ROUND(COALESCE(total_length_km, 0), 3),
        COALESCE(total_segments, 0),
        ROUND(COALESCE(avg_segment_spacing, 0), 3),
        spatial_data,
        spatial_data;
END;
$$ LANGUAGE plpgsql;

-- =============================================================================
-- DATA EXPORT FUNCTIONS FOR DASHBOARD
-- =============================================================================

-- Function to get GeoJSON for a specific route
CREATE OR REPLACE FUNCTION get_route_geojson(route_option_param VARCHAR DEFAULT NULL)
RETURNS JSON AS $$
BEGIN
    RETURN (
        SELECT json_build_object(
            'type', 'FeatureCollection',
            'features', json_agg(
                json_build_object(
                    'type', 'Feature',
                    'geometry', ST_AsGeoJSON(geom)::json,
                    'properties', json_build_object(
                        'kp', kp,
                        'route_option', route_option,
                        'construction_type', construction_type,
                        'total_cost', total_est_cost,
                        'risk_class', overall_risk_class,
                        'elevation', elevation_m,
                        'slope', slope_angle_degrees,
                        'soil_type', soil_classification
                    )
                )
            )
        )
        FROM pipeline_kp_data 
        WHERE (route_option_param IS NULL OR route_option = route_option_param)
        AND geom IS NOT NULL
    );
END;
$$ LANGUAGE plpgsql;

-- Function to get route centerlines as GeoJSON
CREATE OR REPLACE FUNCTION get_route_centerlines_geojson()
RETURNS JSON AS $$
BEGIN
    RETURN (
        SELECT json_build_object(
            'type', 'FeatureCollection',
            'features', json_agg(
                json_build_object(
                    'type', 'Feature',
                    'geometry', ST_AsGeoJSON(geom)::json,
                    'properties', json_build_object(
                        'route_name', route_name,
                        'route_option', route_option,
                        'length_km', length_km
                    )
                )
            )
        )
        FROM pipeline_routes 
        WHERE geom IS NOT NULL
    );
END;
$$ LANGUAGE plpgsql;

-- =============================================================================
-- UTILITY FUNCTIONS
-- =============================================================================

-- Function to refresh analysis results
CREATE OR REPLACE FUNCTION refresh_analysis_results()
RETURNS TEXT AS $$
DECLARE
    route_record RECORD;
    result_text TEXT := '';
BEGIN
    -- Clear existing analysis results
    DELETE FROM pipeline_analysis_results;
    
    -- Generate new analysis results for each route
    FOR route_record IN 
        SELECT DISTINCT route_option 
        FROM pipeline_kp_data 
        WHERE route_option IS NOT NULL
    LOOP
        -- Insert cost analysis
        INSERT INTO pipeline_analysis_results (route_id, analysis_type, result_data, analysis_version)
        SELECT 
            r.id,
            'cost_analysis',
            (SELECT cost_breakdown FROM calculate_route_cost_breakdown(route_record.route_option) LIMIT 1),
            '1.0'
        FROM pipeline_routes r 
        WHERE r.route_option = route_record.route_option;
        
        -- Insert risk analysis
        INSERT INTO pipeline_analysis_results (route_id, analysis_type, result_data, analysis_version)
        SELECT 
            r.id,
            'risk_analysis',
            (SELECT risk_distribution FROM calculate_route_risk_analysis(route_record.route_option) LIMIT 1),
            '1.0'
        FROM pipeline_routes r 
        WHERE r.route_option = route_record.route_option;
        
        result_text := result_text || 'Processed ' || route_record.route_option || '; ';
    END LOOP;
    
    RETURN 'Analysis results refreshed for routes: ' || result_text;
END;
$$ LANGUAGE plpgsql;

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_pipeline_kp_data_construction_type ON pipeline_kp_data(construction_type);
CREATE INDEX IF NOT EXISTS idx_pipeline_kp_data_risk_class ON pipeline_kp_data(overall_risk_class);
CREATE INDEX IF NOT EXISTS idx_pipeline_kp_data_elevation ON pipeline_kp_data(elevation_m);
CREATE INDEX IF NOT EXISTS idx_pipeline_kp_data_slope ON pipeline_kp_data(slope_angle_degrees);

-- Grant execute permissions on functions (adjust as needed)
-- GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO pipeline_user;
