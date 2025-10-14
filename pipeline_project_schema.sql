-- Pipeline Project PostGIS Database Schema
-- Handles project data from frontend form and KML polyline uploads

-- Enable PostGIS extensions
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS postgis_raster;

-- =============================================================================
-- PROJECTS TABLE - Stores project metadata from form
-- =============================================================================

CREATE TABLE IF NOT EXISTS pipeline_projects (
    id SERIAL PRIMARY KEY,
    project_name VARCHAR(255) NOT NULL,
    development_year INTEGER,
    row_type VARCHAR(50), -- 'single' or 'multi'
    province_territory VARCHAR(10), -- Province/territory code (AB, BC, etc.)
    pipeline_diameter DECIMAL(5,2), -- Diameter in inches
    diameter_unit VARCHAR(10) DEFAULT 'inches',
    is_custom_diameter BOOLEAN DEFAULT FALSE,
    
    -- Metadata
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    created_by VARCHAR(100),
    
    -- Project status
    status VARCHAR(20) DEFAULT 'active', -- active, archived, deleted
    
    -- Project lifecycle status
    project_status VARCHAR(50), -- Concept, Pre-FEED, FEED, etc.
    
    -- Additional project metadata as JSON
    metadata JSONB DEFAULT '{}'::jsonb
);

-- Create indexes
CREATE INDEX idx_pipeline_projects_name ON pipeline_projects(project_name);
CREATE INDEX idx_pipeline_projects_year ON pipeline_projects(development_year);
CREATE INDEX idx_pipeline_projects_province ON pipeline_projects(province_territory);
CREATE INDEX idx_pipeline_projects_status ON pipeline_projects(status);
CREATE INDEX idx_pipeline_projects_project_status ON pipeline_projects(project_status);

-- =============================================================================
-- PIPELINE ROUTES TABLE - Stores KML polyline data
-- =============================================================================

CREATE TABLE IF NOT EXISTS pipeline_routes (
    id SERIAL PRIMARY KEY,
    project_id INTEGER REFERENCES pipeline_projects(id) ON DELETE CASCADE,
    
    -- Route identification
    route_name VARCHAR(255),
    option_number VARCHAR(50), -- Option 1, Option 2, etc.
    route_description TEXT,
    
    -- Geometry - KML polyline as LineString
    geom GEOMETRY(LineString, 4326), -- WGS84 coordinate system
    
    -- Calculated properties
    length_km DECIMAL(10,3), -- Length in kilometers
    length_m DECIMAL(10,2),  -- Length in meters
    
    -- KML metadata
    kml_filename VARCHAR(255),
    kml_upload_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    original_kml_data TEXT, -- Store original KML for reference
    
    -- Route properties from KML
    kml_properties JSONB DEFAULT '{}'::jsonb,
    
    -- Timestamps
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create spatial index on geometry
CREATE INDEX idx_pipeline_routes_geom ON pipeline_routes USING GIST(geom);
CREATE INDEX idx_pipeline_routes_project ON pipeline_routes(project_id);
CREATE INDEX idx_pipeline_routes_option ON pipeline_routes(option_number);

-- =============================================================================
-- ROUTE ANALYSIS TABLE - For future spatial analysis results
-- =============================================================================

CREATE TABLE IF NOT EXISTS route_analysis (
    id SERIAL PRIMARY KEY,
    route_id INTEGER REFERENCES pipeline_routes(id) ON DELETE CASCADE,
    
    -- Analysis type and results
    analysis_type VARCHAR(100), -- 'terrain', 'soil', 'environmental', etc.
    analysis_results JSONB,
    
    -- Statistical data
    min_value DECIMAL(10,4),
    max_value DECIMAL(10,4),
    mean_value DECIMAL(10,4),
    median_value DECIMAL(10,4),
    std_dev DECIMAL(10,4),
    
    -- Analysis metadata
    analysis_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    analysis_parameters JSONB DEFAULT '{}'::jsonb
);

CREATE INDEX idx_route_analysis_route ON route_analysis(route_id);
CREATE INDEX idx_route_analysis_type ON route_analysis(analysis_type);

-- =============================================================================
-- FUNCTIONS FOR DATA OPERATIONS
-- =============================================================================

-- Function to calculate route length when geometry is inserted/updated
CREATE OR REPLACE FUNCTION calculate_route_length()
RETURNS TRIGGER AS $$
BEGIN
    -- Calculate length in meters and kilometers
    NEW.length_m = ST_Length(ST_Transform(NEW.geom, 3857)); -- Web Mercator for accurate length
    NEW.length_km = NEW.length_m / 1000.0;
    
    -- Update timestamp
    NEW.updated_at = CURRENT_TIMESTAMP;
    
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Trigger to automatically calculate route length
DROP TRIGGER IF EXISTS trigger_calculate_route_length ON pipeline_routes;
CREATE TRIGGER trigger_calculate_route_length
    BEFORE INSERT OR UPDATE OF geom ON pipeline_routes
    FOR EACH ROW
    EXECUTE FUNCTION calculate_route_length();

-- Function to update project timestamp when routes are modified
CREATE OR REPLACE FUNCTION update_project_timestamp()
RETURNS TRIGGER AS $$
BEGIN
    UPDATE pipeline_projects 
    SET updated_at = CURRENT_TIMESTAMP 
    WHERE id = COALESCE(NEW.project_id, OLD.project_id);
    
    RETURN COALESCE(NEW, OLD);
END;
$$ LANGUAGE plpgsql;

-- Trigger to update project timestamp
DROP TRIGGER IF EXISTS trigger_update_project_timestamp ON pipeline_routes;
CREATE TRIGGER trigger_update_project_timestamp
    AFTER INSERT OR UPDATE OR DELETE ON pipeline_routes
    FOR EACH ROW
    EXECUTE FUNCTION update_project_timestamp();

-- =============================================================================
-- UTILITY FUNCTIONS FOR API
-- =============================================================================

-- Function to get project with route count
CREATE OR REPLACE FUNCTION get_project_summary(project_id_param INTEGER)
RETURNS TABLE(
    id INTEGER,
    project_name VARCHAR,
    development_year INTEGER,
    row_type VARCHAR,
    province_territory VARCHAR,
    pipeline_diameter DECIMAL,
    route_count BIGINT,
    total_length_km DECIMAL,
    created_at TIMESTAMP,
    updated_at TIMESTAMP
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        p.id,
        p.project_name,
        p.development_year,
        p.row_type,
        p.province_territory,
        p.pipeline_diameter,
        COUNT(r.id) as route_count,
        COALESCE(SUM(r.length_km), 0) as total_length_km,
        p.created_at,
        p.updated_at
    FROM pipeline_projects p
    LEFT JOIN pipeline_routes r ON p.id = r.project_id
    WHERE p.id = project_id_param
    GROUP BY p.id, p.project_name, p.development_year, p.row_type, 
             p.province_territory, p.pipeline_diameter, p.created_at, p.updated_at;
END;
$$ LANGUAGE plpgsql;

-- Function to get routes as GeoJSON for a project
CREATE OR REPLACE FUNCTION get_project_routes_geojson(project_id_param INTEGER)
RETURNS JSON AS $$
DECLARE
    result JSON;
BEGIN
    SELECT json_build_object(
        'type', 'FeatureCollection',
        'features', json_agg(
            json_build_object(
                'type', 'Feature',
                'id', r.id,
                'properties', json_build_object(
                    'route_name', r.route_name,
                    'option_number', r.option_number,
                    'length_km', r.length_km,
                    'length_m', r.length_m,
                    'kml_filename', r.kml_filename,
                    'upload_date', r.kml_upload_date
                ),
                'geometry', ST_AsGeoJSON(r.geom)::json
            )
        )
    ) INTO result
    FROM pipeline_routes r
    WHERE r.project_id = project_id_param;
    
    RETURN COALESCE(result, '{"type":"FeatureCollection","features":[]}'::json);
END;
$$ LANGUAGE plpgsql;

-- =============================================================================
-- SAMPLE DATA INSERTS (for testing)
-- =============================================================================

-- Insert sample project
INSERT INTO pipeline_projects (
    project_name, 
    development_year, 
    row_type, 
    province_territory, 
    pipeline_diameter,
    created_by
) VALUES (
    'Sample Pipeline Project',
    2024,
    'single',
    'AB',
    24.0,
    'system'
) ON CONFLICT DO NOTHING;

-- =============================================================================
-- PERMISSIONS AND SECURITY
-- =============================================================================

-- Create application user (adjust as needed)
-- CREATE USER pipeline_app WITH PASSWORD 'your_secure_password';
-- GRANT CONNECT ON DATABASE pipeline_analysis TO pipeline_app;
-- GRANT USAGE ON SCHEMA public TO pipeline_app;
-- GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO pipeline_app;
-- GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO pipeline_app;

COMMENT ON TABLE pipeline_projects IS 'Stores pipeline project metadata from frontend form';
COMMENT ON TABLE pipeline_routes IS 'Stores KML polyline data as PostGIS LineString geometries';
COMMENT ON TABLE route_analysis IS 'Stores spatial analysis results for routes';
