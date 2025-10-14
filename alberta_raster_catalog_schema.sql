-- =====================================================================================
-- ALBERTA RASTER CATALOG SCHEMA - OPTIMIZED FOR YOUR DATA STRUCTURE
-- =====================================================================================
-- Based on actual data structure analysis:
-- - NTS GeoJSON with NTS_SNRC attribute
-- - Rasters organized by category folders
-- - Naming pattern: {NTS_SNRC}_{DatasetType}.{extension}

-- Enable PostGIS extensions
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS postgis_raster;

-- =====================================================================================
-- 1. PROVINCES TABLE
-- =====================================================================================
CREATE TABLE IF NOT EXISTS provinces (
    id SERIAL PRIMARY KEY,
    province_code VARCHAR(10) NOT NULL UNIQUE,  -- 'AB', 'BC', 'SK', etc.
    province_name VARCHAR(50) NOT NULL,         -- 'Alberta', 'British Columbia'
    default_epsg INTEGER,                       -- Default coordinate system
    data_directory TEXT,                        -- Base path to province data
    created_at TIMESTAMP DEFAULT NOW()
);

-- =====================================================================================
-- 2. NTS GRID SQUARES TABLE (PROVINCE-SPECIFIC)
-- =====================================================================================
CREATE TABLE IF NOT EXISTS nts_grid_squares (
    id SERIAL PRIMARY KEY,
    province_code VARCHAR(10) NOT NULL REFERENCES provinces(province_code),
    nts_snrc VARCHAR(10) NOT NULL,              -- From your NTS_SNRC attribute
    name_eng VARCHAR(100),                      -- English name
    name_fra VARCHAR(100),                      -- French name (if available)
    area_ha NUMERIC,                            -- Area in hectares
    genesis_llm_priority INTEGER,               -- Your custom priority field
    caribou_sub_regional_plan VARCHAR(100),     -- Your caribou planning field
    genesis_llm_model_idea VARCHAR(100),        -- Your model idea field
    reporting_grid VARCHAR(20),                 -- Your reporting grid field
    geom GEOMETRY(MULTIPOLYGON, 3005),          -- Geometry in BC Albers (your native CRS)
    geom_wgs84 GEOMETRY(MULTIPOLYGON, 4326),    -- Transformed to WGS84 for web display
    created_at TIMESTAMP DEFAULT NOW(),
    
    UNIQUE(province_code, nts_snrc)
);

-- Spatial indexes
CREATE INDEX IF NOT EXISTS idx_nts_grid_geom ON nts_grid_squares USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_nts_grid_geom_wgs84 ON nts_grid_squares USING GIST (geom_wgs84);
CREATE INDEX IF NOT EXISTS idx_nts_grid_province ON nts_grid_squares (province_code);
CREATE INDEX IF NOT EXISTS idx_nts_grid_snrc ON nts_grid_squares (nts_snrc);

-- =====================================================================================
-- 3. RASTER DATASET CATEGORIES
-- =====================================================================================
CREATE TABLE IF NOT EXISTS raster_categories (
    id SERIAL PRIMARY KEY,
    category_name VARCHAR(50) NOT NULL UNIQUE,  -- 'Elevation', 'Slope', 'Slope_Aspect'
    folder_name VARCHAR(50) NOT NULL,           -- Actual folder name in filesystem
    description TEXT,
    units VARCHAR(20),                          -- 'meters', 'degrees', 'percent'
    data_type VARCHAR(20),                      -- 'float32', 'int16', etc.
    nodata_value NUMERIC,
    typical_resolution_meters NUMERIC,
    created_at TIMESTAMP DEFAULT NOW()
);

-- =====================================================================================
-- 4. RASTER CATALOG (PROVINCE + CATEGORY ORGANIZED)
-- =====================================================================================
CREATE TABLE IF NOT EXISTS raster_catalog (
    id SERIAL PRIMARY KEY,
    province_code VARCHAR(10) NOT NULL REFERENCES provinces(province_code),
    nts_snrc VARCHAR(10) NOT NULL,
    category_id INTEGER NOT NULL REFERENCES raster_categories(id),
    file_path TEXT NOT NULL,                    -- Full absolute path
    file_name VARCHAR(255) NOT NULL,            -- Just filename (e.g., 073L_Elevation.tif)
    file_extension VARCHAR(10),                 -- .tif, .tiff, etc.
    file_size_bytes BIGINT,
    coordinate_system INTEGER,                  -- EPSG code from raster
    pixel_width NUMERIC,
    pixel_height NUMERIC,
    raster_width INTEGER,
    raster_height INTEGER,
    extent_geom GEOMETRY(POLYGON, 4326),        -- Raster extent in WGS84
    is_available BOOLEAN DEFAULT TRUE,
    last_verified TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    
    UNIQUE(province_code, nts_snrc, category_id),
    FOREIGN KEY (province_code, nts_snrc) REFERENCES nts_grid_squares(province_code, nts_snrc)
);

-- Indexes for raster catalog
CREATE INDEX IF NOT EXISTS idx_raster_catalog_province ON raster_catalog (province_code);
CREATE INDEX IF NOT EXISTS idx_raster_catalog_nts ON raster_catalog (nts_snrc);
CREATE INDEX IF NOT EXISTS idx_raster_catalog_category ON raster_catalog (category_id);
CREATE INDEX IF NOT EXISTS idx_raster_catalog_extent ON raster_catalog USING GIST (extent_geom);
CREATE INDEX IF NOT EXISTS idx_raster_catalog_available ON raster_catalog (is_available);

-- =====================================================================================
-- 5. ROUTE NTS INTERSECTIONS (LINKS ROUTES TO REQUIRED NTS SHEETS)
-- =====================================================================================
CREATE TABLE IF NOT EXISTS route_nts_intersections (
    id SERIAL PRIMARY KEY,
    project_id INTEGER NOT NULL REFERENCES pipeline_projects(id),
    route_id INTEGER NOT NULL REFERENCES pipeline_routes(id),
    province_code VARCHAR(10) NOT NULL,
    nts_snrc VARCHAR(10) NOT NULL,
    intersection_geom GEOMETRY(MULTIPOLYGON, 4326),
    intersection_length_km NUMERIC,
    created_at TIMESTAMP DEFAULT NOW(),
    
    UNIQUE(route_id, province_code, nts_snrc),
    FOREIGN KEY (province_code, nts_snrc) REFERENCES nts_grid_squares(province_code, nts_snrc)
);

CREATE INDEX IF NOT EXISTS idx_route_nts_project ON route_nts_intersections (project_id);
CREATE INDEX IF NOT EXISTS idx_route_nts_route ON route_nts_intersections (route_id);
CREATE INDEX IF NOT EXISTS idx_route_nts_province ON route_nts_intersections (province_code);

-- =====================================================================================
-- 6. RASTER SAMPLE CACHE
-- =====================================================================================
CREATE TABLE IF NOT EXISTS raster_sample_cache (
    id SERIAL PRIMARY KEY,
    kp_point_id INTEGER NOT NULL REFERENCES pipeline_kp_points(id),
    province_code VARCHAR(10) NOT NULL,
    nts_snrc VARCHAR(10) NOT NULL,
    category_id INTEGER NOT NULL REFERENCES raster_categories(id),
    sampled_value NUMERIC,
    sample_method VARCHAR(20) DEFAULT 'bilinear',
    sample_timestamp TIMESTAMP DEFAULT NOW(),
    
    UNIQUE(kp_point_id, category_id)
);

CREATE INDEX IF NOT EXISTS idx_sample_cache_kp ON raster_sample_cache (kp_point_id);
CREATE INDEX IF NOT EXISTS idx_sample_cache_category ON raster_sample_cache (category_id);

-- =====================================================================================
-- INITIAL DATA POPULATION
-- =====================================================================================

-- Insert Alberta province
INSERT INTO provinces (province_code, province_name, default_epsg, data_directory) VALUES
('AB', 'Alberta', 3005, 'D:\Windsurf_Projects\Dasbhaord IDEA\Data_Catelogue\Alberta')
ON CONFLICT (province_code) DO UPDATE SET
    province_name = EXCLUDED.province_name,
    default_epsg = EXCLUDED.default_epsg,
    data_directory = EXCLUDED.data_directory;

-- Insert raster categories based on your folder structure
INSERT INTO raster_categories (category_name, folder_name, description, units, data_type, typical_resolution_meters) VALUES
('elevation', 'Elevation', 'Digital Elevation Model', 'meters', 'float32', 10),
('slope', 'Slope', 'Slope percentage derived from DEM', 'percent', 'float32', 10),
('slope_aspect', 'Slope_Aspect', 'Slope aspect (direction) in degrees', 'degrees', 'float32', 10)
ON CONFLICT (category_name) DO UPDATE SET
    folder_name = EXCLUDED.folder_name,
    description = EXCLUDED.description,
    units = EXCLUDED.units,
    data_type = EXCLUDED.data_type,
    typical_resolution_meters = EXCLUDED.typical_resolution_meters;

-- =====================================================================================
-- HELPER VIEWS
-- =====================================================================================

-- View to see available rasters by province and NTS
CREATE OR REPLACE VIEW v_raster_availability AS
SELECT 
    p.province_name,
    nts.nts_snrc,
    nts.name_eng as nts_name,
    rc.category_name,
    r.file_name,
    r.is_available,
    r.file_size_bytes / 1024 / 1024 as file_size_mb,
    r.last_verified
FROM nts_grid_squares nts
JOIN provinces p ON nts.province_code = p.province_code
LEFT JOIN raster_catalog r ON nts.province_code = r.province_code AND nts.nts_snrc = r.nts_snrc
LEFT JOIN raster_categories rc ON r.category_id = rc.id
ORDER BY p.province_name, nts.nts_snrc, rc.category_name;

-- View to see NTS coverage statistics
CREATE OR REPLACE VIEW v_nts_coverage_stats AS
SELECT 
    p.province_name,
    COUNT(DISTINCT nts.nts_snrc) as total_nts_sheets,
    COUNT(DISTINCT r.nts_snrc) as nts_with_rasters,
    COUNT(r.id) as total_raster_files,
    ROUND(COUNT(DISTINCT r.nts_snrc)::numeric / COUNT(DISTINCT nts.nts_snrc) * 100, 1) as coverage_percent
FROM provinces p
LEFT JOIN nts_grid_squares nts ON p.province_code = nts.province_code
LEFT JOIN raster_catalog r ON nts.province_code = r.province_code AND nts.nts_snrc = r.nts_snrc AND r.is_available = true
GROUP BY p.province_code, p.province_name
ORDER BY p.province_name;

COMMENT ON TABLE nts_grid_squares IS 'NTS grid squares with province-specific attributes from GeoJSON files';
COMMENT ON TABLE raster_categories IS 'Categories of raster datasets matching folder structure';
COMMENT ON TABLE raster_catalog IS 'Catalog of raster files organized by province, NTS sheet, and category';
COMMENT ON VIEW v_raster_availability IS 'Shows raster file availability across NTS sheets';
COMMENT ON VIEW v_nts_coverage_stats IS 'Statistics on raster coverage by province';
