-- =====================================================================================
-- NTS RASTER CATALOG SCHEMA FOR PIPELINE ANALYSIS
-- =====================================================================================
-- This schema supports multiple rasters organized by NTS (National Topographic System) squares
-- for efficient spatial sampling along pipeline routes

-- Enable PostGIS extensions if not already enabled
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS postgis_raster;

-- =====================================================================================
-- 1. NTS GRID REFERENCE TABLE
-- =====================================================================================
-- Stores the boundaries and metadata for each NTS square
CREATE TABLE IF NOT EXISTS nts_grid_squares (
    id SERIAL PRIMARY KEY,
    nts_sheet VARCHAR(10) NOT NULL UNIQUE,  -- e.g., '092G', '092H', '093A'
    nts_name VARCHAR(100),                   -- Human readable name
    scale_series VARCHAR(10) NOT NULL,       -- '1:50000', '1:250000', etc.
    province VARCHAR(50),                    -- Province/Territory
    geom GEOMETRY(POLYGON, 4326) NOT NULL,   -- Boundary polygon in WGS84
    geom_utm GEOMETRY(POLYGON, 3156),        -- Boundary in UTM Zone 9N for calculations
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Spatial indexes for efficient lookups
CREATE INDEX IF NOT EXISTS idx_nts_grid_geom ON nts_grid_squares USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_nts_grid_geom_utm ON nts_grid_squares USING GIST (geom_utm);
CREATE INDEX IF NOT EXISTS idx_nts_sheet ON nts_grid_squares (nts_sheet);

-- =====================================================================================
-- 2. RASTER DATASET TYPES
-- =====================================================================================
-- Define the types of raster datasets available
CREATE TABLE IF NOT EXISTS raster_dataset_types (
    id SERIAL PRIMARY KEY,
    dataset_name VARCHAR(50) NOT NULL UNIQUE,  -- 'elevation', 'ndvi', 'canopy_height', etc.
    description TEXT,
    units VARCHAR(20),                         -- 'meters', 'index', 'percent', etc.
    data_type VARCHAR(20),                     -- 'float32', 'int16', 'uint8', etc.
    nodata_value NUMERIC,
    resolution_meters NUMERIC,                 -- Pixel resolution in meters
    created_at TIMESTAMP DEFAULT NOW()
);

-- =====================================================================================
-- 3. RASTER CATALOG TABLE
-- =====================================================================================
-- Links raster files to NTS squares and dataset types
CREATE TABLE IF NOT EXISTS raster_catalog (
    id SERIAL PRIMARY KEY,
    province VARCHAR(50) NOT NULL,             -- Province/Territory name
    nts_sheet VARCHAR(10),                     -- NTS sheet (nullable for non-NTS organized data)
    dataset_type_id INTEGER NOT NULL REFERENCES raster_dataset_types(id),
    file_path TEXT NOT NULL,                   -- Full path to raster file
    file_name VARCHAR(255) NOT NULL,           -- Just the filename
    file_size_bytes BIGINT,
    coordinate_system INTEGER,                 -- EPSG code
    pixel_width NUMERIC,
    pixel_height NUMERIC,
    raster_width INTEGER,                      -- Number of columns
    raster_height INTEGER,                     -- Number of rows
    extent_geom GEOMETRY(POLYGON, 4326),       -- Actual raster extent
    is_available BOOLEAN DEFAULT TRUE,         -- File exists and is accessible
    last_verified TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    
    -- Constraints
    UNIQUE(province, nts_sheet, dataset_type_id) -- One raster per dataset type per NTS sheet per province
);

-- Indexes for efficient lookups
CREATE INDEX IF NOT EXISTS idx_raster_catalog_province ON raster_catalog (province);
CREATE INDEX IF NOT EXISTS idx_raster_catalog_nts ON raster_catalog (nts_sheet);
CREATE INDEX IF NOT EXISTS idx_raster_catalog_dataset ON raster_catalog (dataset_type_id);
CREATE INDEX IF NOT EXISTS idx_raster_catalog_extent ON raster_catalog USING GIST (extent_geom);
CREATE INDEX IF NOT EXISTS idx_raster_catalog_available ON raster_catalog (is_available);

-- =====================================================================================
-- 4. PIPELINE ROUTE RASTER REQUIREMENTS
-- =====================================================================================
-- Links pipeline routes to the NTS sheets they intersect
CREATE TABLE IF NOT EXISTS route_nts_intersections (
    id SERIAL PRIMARY KEY,
    project_id INTEGER NOT NULL REFERENCES pipeline_projects(id),
    route_id INTEGER NOT NULL REFERENCES pipeline_routes(id),
    nts_sheet VARCHAR(10) NOT NULL REFERENCES nts_grid_squares(nts_sheet),
    intersection_geom GEOMETRY(MULTIPOLYGON, 4326), -- The actual intersection area
    intersection_length_km NUMERIC,                  -- Length of route within this NTS sheet
    created_at TIMESTAMP DEFAULT NOW(),
    
    UNIQUE(route_id, nts_sheet)
);

CREATE INDEX IF NOT EXISTS idx_route_nts_project ON route_nts_intersections (project_id);
CREATE INDEX IF NOT EXISTS idx_route_nts_route ON route_nts_intersections (route_id);
CREATE INDEX IF NOT EXISTS idx_route_nts_sheet ON route_nts_intersections (nts_sheet);

-- =====================================================================================
-- 5. RASTER SAMPLING CACHE
-- =====================================================================================
-- Cache sampled raster values to avoid repeated processing
CREATE TABLE IF NOT EXISTS raster_sample_cache (
    id SERIAL PRIMARY KEY,
    kp_point_id INTEGER NOT NULL REFERENCES pipeline_kp_points(id),
    dataset_type_id INTEGER NOT NULL REFERENCES raster_dataset_types(id),
    nts_sheet VARCHAR(10) NOT NULL,
    sampled_value NUMERIC,
    sample_method VARCHAR(20) DEFAULT 'bilinear', -- 'nearest', 'bilinear', 'cubic'
    sample_timestamp TIMESTAMP DEFAULT NOW(),
    
    UNIQUE(kp_point_id, dataset_type_id)
);

CREATE INDEX IF NOT EXISTS idx_sample_cache_kp ON raster_sample_cache (kp_point_id);
CREATE INDEX IF NOT EXISTS idx_sample_cache_dataset ON raster_sample_cache (dataset_type_id);

-- =====================================================================================
-- SAMPLE DATA INSERTS
-- =====================================================================================

-- Insert common raster dataset types
INSERT INTO raster_dataset_types (dataset_name, description, units, data_type, nodata_value, resolution_meters) VALUES
('elevation', 'Digital Elevation Model', 'meters', 'float32', -9999, 10),
('slope', 'Slope percentage', 'percent', 'float32', -9999, 10),
('aspect', 'Slope aspect', 'degrees', 'float32', -9999, 10),
('ndvi', 'Normalized Difference Vegetation Index', 'index', 'float32', -9999, 10),
('canopy_height', 'Canopy Height Model', 'meters', 'float32', -9999, 10),
('biomass', 'Above Ground Biomass', 'tonnes/hectare', 'float32', -9999, 10),
('soil_organic_matter', 'Soil Organic Matter', 'percent', 'float32', -9999, 10),
('caribou_occupancy', 'Caribou Habitat Occupancy', 'probability', 'float32', -9999, 10),
('moose_occupancy', 'Moose Habitat Occupancy', 'probability', 'float32', -9999, 10),
('wolf_occupancy', 'Wolf Habitat Occupancy', 'probability', 'float32', -9999, 10)
ON CONFLICT (dataset_name) DO NOTHING;

-- Sample NTS grid squares (you'll need to populate these with actual boundaries)
INSERT INTO nts_grid_squares (nts_sheet, nts_name, scale_series, province) VALUES
('092G', 'Dawson Creek', '1:250000', 'British Columbia'),
('092H', 'Fort St. John', '1:250000', 'British Columbia'),
('093A', 'Fort Nelson', '1:250000', 'British Columbia'),
('093B', 'Maxhamish Lake', '1:250000', 'British Columbia')
ON CONFLICT (nts_sheet) DO NOTHING;

COMMENT ON TABLE nts_grid_squares IS 'NTS grid square boundaries for organizing raster datasets';
COMMENT ON TABLE raster_dataset_types IS 'Types of raster datasets available for sampling';
COMMENT ON TABLE raster_catalog IS 'Catalog of raster files organized by NTS sheet and dataset type';
COMMENT ON TABLE route_nts_intersections IS 'Links pipeline routes to NTS sheets they intersect';
COMMENT ON TABLE raster_sample_cache IS 'Cache of sampled raster values to improve performance';
