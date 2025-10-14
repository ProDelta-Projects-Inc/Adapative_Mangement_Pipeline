-- =====================================================================================
-- PIPELINE ANALYSIS SYSTEM - COMPREHENSIVE POSTGIS SCHEMA
-- =====================================================================================
-- Enhanced schema for complete pipeline route analysis with spatial data processing
-- Coordinate System: EPSG:3005 (BC Albers) for Canada-wide analysis
-- Reference Structure: PROJECT → ROUTE → KP for side-by-side analysis

-- Enable PostGIS extensions
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS postgis_raster;

-- =====================================================================================
-- CORE PIPELINE STRUCTURE (Enhanced from existing)
-- =====================================================================================

-- Enhanced Projects Table
ALTER TABLE pipeline_projects ADD COLUMN IF NOT EXISTS row_width_meters NUMERIC(6,2);
ALTER TABLE pipeline_projects ADD COLUMN IF NOT EXISTS flow_direction VARCHAR(20); -- 'north_to_south', 'south_to_north', etc.
ALTER TABLE pipeline_projects ADD COLUMN IF NOT EXISTS kp_start_location VARCHAR(20); -- 'north', 'south', 'east', 'west'
ALTER TABLE pipeline_projects ADD COLUMN IF NOT EXISTS analysis_status VARCHAR(50) DEFAULT 'pending'; -- 'pending', 'processing', 'completed', 'error'
ALTER TABLE pipeline_projects ADD COLUMN IF NOT EXISTS last_analysis_date TIMESTAMP;

-- Enhanced Routes Table - Add BC Albers geometry
ALTER TABLE pipeline_routes ADD COLUMN IF NOT EXISTS geom_albers GEOMETRY(LineString, 3005);
ALTER TABLE pipeline_routes ADD COLUMN IF NOT EXISTS total_kp_points INTEGER DEFAULT 0;
ALTER TABLE pipeline_routes ADD COLUMN IF NOT EXISTS analysis_ready BOOLEAN DEFAULT FALSE;

-- Create spatial index for BC Albers geometry
CREATE INDEX IF NOT EXISTS idx_pipeline_routes_geom_albers ON pipeline_routes USING GIST(geom_albers);

-- =====================================================================================
-- KP POINTS AND SAMPLE AREAS
-- =====================================================================================

-- KP Points Table (10-meter intervals)
CREATE TABLE IF NOT EXISTS pipeline_kp_points (
    id SERIAL PRIMARY KEY,
    project_id INTEGER REFERENCES pipeline_projects(id) ON DELETE CASCADE,
    route_id INTEGER REFERENCES pipeline_routes(id) ON DELETE CASCADE,
    
    -- KP Information
    kp_value NUMERIC(10,3), -- e.g., 11630.000
    distance_from_start NUMERIC(10,3), -- meters from KP 0+000
    kp_formatted VARCHAR(20), -- e.g., "116+30"
    
    -- Geometry (both coordinate systems)
    geom_wgs84 GEOMETRY(Point, 4326), -- For web display
    geom_albers GEOMETRY(Point, 3005), -- For analysis
    
    -- Metadata
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    analysis_complete BOOLEAN DEFAULT FALSE
);

-- Sample Areas Table (Voronoi polygons clipped to ROW)
CREATE TABLE IF NOT EXISTS pipeline_sample_areas (
    id SERIAL PRIMARY KEY,
    project_id INTEGER REFERENCES pipeline_projects(id) ON DELETE CASCADE,
    route_id INTEGER REFERENCES pipeline_routes(id) ON DELETE CASCADE,
    kp_point_id INTEGER REFERENCES pipeline_kp_points(id) ON DELETE CASCADE,
    
    -- KP Reference
    kp_value NUMERIC(10,3),
    
    -- Area Properties
    area_m2 NUMERIC(12,3),
    area_hectares NUMERIC(10,4),
    
    -- Geometry (both coordinate systems)
    geom_wgs84 GEOMETRY(Polygon, 4326), -- For web display
    geom_albers GEOMETRY(Polygon, 3005), -- For analysis
    
    -- Metadata
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    analysis_complete BOOLEAN DEFAULT FALSE
);

-- Create indexes
CREATE INDEX idx_kp_points_route ON pipeline_kp_points(route_id);
CREATE INDEX idx_kp_points_kp_value ON pipeline_kp_points(kp_value);
CREATE INDEX idx_kp_points_geom_albers ON pipeline_kp_points USING GIST(geom_albers);

CREATE INDEX idx_sample_areas_route ON pipeline_sample_areas(route_id);
CREATE INDEX idx_sample_areas_kp_value ON pipeline_sample_areas(kp_value);
CREATE INDEX idx_sample_areas_geom_albers ON pipeline_sample_areas USING GIST(geom_albers);

-- =====================================================================================
-- ANALYSIS RESULTS TABLES
-- =====================================================================================

-- 1. Vector Analysis Results
CREATE TABLE IF NOT EXISTS pipeline_vector_analysis (
    id SERIAL PRIMARY KEY,
    project_id INTEGER REFERENCES pipeline_projects(id) ON DELETE CASCADE,
    route_id INTEGER REFERENCES pipeline_routes(id) ON DELETE CASCADE,
    kp_point_id INTEGER REFERENCES pipeline_kp_points(id) ON DELETE CASCADE,
    
    -- KP Reference
    kp_value NUMERIC(10,3),
    
    -- Vector Analysis Results
    azimuth_degrees NUMERIC(6,2), -- Pipeline direction at this KP
    deflection_angle NUMERIC(6,2), -- Change in direction from previous segment
    segment_length_m NUMERIC(8,2), -- Length of this 10m segment
    area_hectares NUMERIC(10,4), -- Area of sample polygon
    
    -- Metadata
    calculated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. Infrastructure Crossings Analysis
CREATE TABLE IF NOT EXISTS pipeline_crossings (
    id SERIAL PRIMARY KEY,
    project_id INTEGER REFERENCES pipeline_projects(id) ON DELETE CASCADE,
    route_id INTEGER REFERENCES pipeline_routes(id) ON DELETE CASCADE,
    kp_point_id INTEGER REFERENCES pipeline_kp_points(id) ON DELETE CASCADE,
    
    -- KP Reference
    kp_value NUMERIC(10,3),
    
    -- Crossing Information
    crossing_type VARCHAR(50), -- 'existing_pipeline', 'road', 'creek', 'railroad', 'powerline'
    crossing_count INTEGER DEFAULT 0,
    crossing_length_m NUMERIC(10,2), -- Total length of crossings in this segment
    crossing_details JSONB, -- Detailed crossing information
    
    -- Metadata
    analyzed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 3. Terrain Analysis Results
CREATE TABLE IF NOT EXISTS pipeline_terrain_analysis (
    id SERIAL PRIMARY KEY,
    project_id INTEGER REFERENCES pipeline_projects(id) ON DELETE CASCADE,
    route_id INTEGER REFERENCES pipeline_routes(id) ON DELETE CASCADE,
    kp_point_id INTEGER REFERENCES pipeline_kp_points(id) ON DELETE CASCADE,
    
    -- KP Reference
    kp_value NUMERIC(10,3),
    
    -- Terrain Data (from 10m DEM rasters)
    elevation_m NUMERIC(8,2),
    slope_degrees NUMERIC(5,2),
    slope_percent NUMERIC(6,2),
    slope_aspect_degrees NUMERIC(6,2), -- 0-360 degrees
    slope_aspect_cardinal VARCHAR(10), -- N, NE, E, SE, S, SW, W, NW
    
    -- Soil Information
    soil_type VARCHAR(100),
    soil_classification VARCHAR(50),
    
    -- Metadata
    sampled_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 4. Vegetation Analysis Results
CREATE TABLE IF NOT EXISTS pipeline_vegetation_analysis (
    id SERIAL PRIMARY KEY,
    project_id INTEGER REFERENCES pipeline_projects(id) ON DELETE CASCADE,
    route_id INTEGER REFERENCES pipeline_routes(id) ON DELETE CASCADE,
    kp_point_id INTEGER REFERENCES pipeline_kp_points(id) ON DELETE CASCADE,
    
    -- KP Reference
    kp_value NUMERIC(10,3),
    
    -- Vegetation Data (from 10m rasters)
    ndvi NUMERIC(4,3), -- Normalized Difference Vegetation Index (-1 to 1)
    canopy_height_m NUMERIC(6,2),
    biomass NUMERIC(8,2), -- Biomass measurement
    soil_organic_matter NUMERIC(5,2), -- Percentage
    
    -- Vegetation Composition (percentages)
    percent_softwood NUMERIC(5,2),
    percent_hardwood NUMERIC(5,2),
    percent_herbaceous NUMERIC(5,2),
    percent_bare_ground NUMERIC(5,2),
    
    -- Metadata
    sampled_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 5. Wildlife Occupancy Analysis Results
CREATE TABLE IF NOT EXISTS pipeline_wildlife_analysis (
    id SERIAL PRIMARY KEY,
    project_id INTEGER REFERENCES pipeline_projects(id) ON DELETE CASCADE,
    route_id INTEGER REFERENCES pipeline_routes(id) ON DELETE CASCADE,
    kp_point_id INTEGER REFERENCES pipeline_kp_points(id) ON DELETE CASCADE,
    
    -- KP Reference
    kp_value NUMERIC(10,3),
    
    -- Wildlife Occupancy Data (0-1 probability values)
    caribou_occupancy_1 NUMERIC(4,3),
    caribou_occupancy_2 NUMERIC(4,3),
    moose_occupancy NUMERIC(4,3),
    wolf_occupancy NUMERIC(4,3),
    warbler_occupancy NUMERIC(4,3),
    
    -- Additional wildlife species (expandable)
    additional_species JSONB, -- For future species additions
    
    -- Metadata
    sampled_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- =====================================================================================
-- ANALYSIS PROGRESS TRACKING
-- =====================================================================================

-- Analysis Progress Table
CREATE TABLE IF NOT EXISTS pipeline_analysis_progress (
    id SERIAL PRIMARY KEY,
    project_id INTEGER REFERENCES pipeline_projects(id) ON DELETE CASCADE,
    route_id INTEGER REFERENCES pipeline_routes(id) ON DELETE CASCADE,
    
    -- Progress Information
    analysis_type VARCHAR(50), -- 'sample_areas', 'vector_analysis', 'crossings', 'terrain', 'vegetation', 'wildlife'
    status VARCHAR(20), -- 'pending', 'processing', 'completed', 'error'
    progress_percent INTEGER DEFAULT 0,
    current_step VARCHAR(200),
    total_steps INTEGER,
    completed_steps INTEGER DEFAULT 0,
    
    -- Timing
    started_at TIMESTAMP,
    completed_at TIMESTAMP,
    estimated_completion TIMESTAMP,
    
    -- Error Handling
    error_message TEXT,
    
    -- Metadata
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- =====================================================================================
-- INDEXES FOR PERFORMANCE
-- =====================================================================================

-- Analysis tables indexes
CREATE INDEX idx_vector_analysis_route_kp ON pipeline_vector_analysis(route_id, kp_value);
CREATE INDEX idx_crossings_route_kp ON pipeline_crossings(route_id, kp_value);
CREATE INDEX idx_terrain_analysis_route_kp ON pipeline_terrain_analysis(route_id, kp_value);
CREATE INDEX idx_vegetation_analysis_route_kp ON pipeline_vegetation_analysis(route_id, kp_value);
CREATE INDEX idx_wildlife_analysis_route_kp ON pipeline_wildlife_analysis(route_id, kp_value);

-- Progress tracking indexes
CREATE INDEX idx_analysis_progress_project ON pipeline_analysis_progress(project_id);
CREATE INDEX idx_analysis_progress_route ON pipeline_analysis_progress(route_id);
CREATE INDEX idx_analysis_progress_type ON pipeline_analysis_progress(analysis_type);
CREATE INDEX idx_analysis_progress_status ON pipeline_analysis_progress(status);

-- =====================================================================================
-- UTILITY FUNCTIONS
-- =====================================================================================

-- Function to update route geometry in BC Albers
CREATE OR REPLACE FUNCTION update_route_albers_geometry()
RETURNS TRIGGER AS $$
BEGIN
    -- Transform WGS84 geometry to BC Albers
    NEW.geom_albers = ST_Transform(NEW.geom, 3005);
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Trigger to automatically update BC Albers geometry
DROP TRIGGER IF EXISTS trigger_update_route_albers ON pipeline_routes;
CREATE TRIGGER trigger_update_route_albers
    BEFORE INSERT OR UPDATE OF geom ON pipeline_routes
    FOR EACH ROW
    EXECUTE FUNCTION update_route_albers_geometry();

-- Function to format KP values
CREATE OR REPLACE FUNCTION format_kp_value(kp_meters NUMERIC)
RETURNS VARCHAR AS $$
DECLARE
    km_part INTEGER;
    m_part INTEGER;
BEGIN
    km_part := FLOOR(kp_meters / 1000);
    m_part := (kp_meters % 1000)::INTEGER;
    RETURN km_part || '+' || LPAD(m_part::TEXT, 3, '0');
END;
$$ LANGUAGE plpgsql;

-- =====================================================================================
-- COMMENTS AND DOCUMENTATION
-- =====================================================================================

COMMENT ON TABLE pipeline_kp_points IS 'KP points at 10-meter intervals along pipeline routes';
COMMENT ON TABLE pipeline_sample_areas IS 'Voronoi polygons clipped to ROW for spatial analysis';
COMMENT ON TABLE pipeline_vector_analysis IS 'Vector analysis results: azimuth, deflection, area calculations';
COMMENT ON TABLE pipeline_crossings IS 'Infrastructure crossing analysis results';
COMMENT ON TABLE pipeline_terrain_analysis IS 'Terrain analysis from DEM rasters: elevation, slope, aspect';
COMMENT ON TABLE pipeline_vegetation_analysis IS 'Vegetation analysis from raster data: NDVI, canopy, biomass';
COMMENT ON TABLE pipeline_wildlife_analysis IS 'Wildlife occupancy model results';
COMMENT ON TABLE pipeline_analysis_progress IS 'Progress tracking for batch analysis operations';

-- =====================================================================================
-- SCHEMA VERSION TRACKING
-- =====================================================================================

CREATE TABLE IF NOT EXISTS schema_version (
    version VARCHAR(20) PRIMARY KEY,
    applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    description TEXT
);

INSERT INTO schema_version (version, description) 
VALUES ('2.0.0', 'Comprehensive pipeline analysis schema with BC Albers support')
ON CONFLICT (version) DO NOTHING;
