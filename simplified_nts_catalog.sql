-- =====================================================================================
-- SIMPLIFIED NTS CATALOG - REPLACE ALBERTA RASTER CATALOG
-- =====================================================================================
-- This replaces the complex alberta-raster-catalog with a clean NTS grid system
-- Ready for frontend testing and sampling

-- =====================================================================================
-- 1. DROP OLD TABLES (if they exist)
-- =====================================================================================
DROP TABLE IF EXISTS alberta_raster_catalog CASCADE;
DROP TABLE IF EXISTS raster_sample_cache CASCADE;
DROP TABLE IF EXISTS route_nts_intersections CASCADE;
DROP TABLE IF EXISTS raster_catalog CASCADE;
DROP TABLE IF EXISTS raster_dataset_types CASCADE;
DROP TABLE IF EXISTS nts_grid_squares CASCADE;

-- =====================================================================================
-- 2. CREATE NTS GRID SQUARES TABLE
-- =====================================================================================
CREATE TABLE nts_grid_squares (
    id SERIAL PRIMARY KEY,
    nts_snrc VARCHAR(10) NOT NULL UNIQUE,
    map_sheet VARCHAR(10),
    map_area VARCHAR(5),
    scale_series VARCHAR(20) DEFAULT '1:250,000',
    province VARCHAR(50) DEFAULT 'Alberta',
    geom GEOMETRY(POLYGON, 3005) NOT NULL,
    area_hectares NUMERIC DEFAULT 1000000,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Spatial index for fast lookups
CREATE INDEX idx_nts_grid_geom ON nts_grid_squares USING GIST (geom);
CREATE INDEX idx_nts_grid_snrc ON nts_grid_squares (nts_snrc);

-- =====================================================================================
-- 3. CREATE RASTER DATASET TYPES
-- =====================================================================================
CREATE TABLE raster_dataset_types (
    id SERIAL PRIMARY KEY,
    category VARCHAR(50) NOT NULL,
    subcategory VARCHAR(50) NOT NULL,
    description TEXT,
    typical_resolution VARCHAR(20) DEFAULT '10m',
    data_type VARCHAR(20) DEFAULT 'float32',
    units VARCHAR(50),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(category, subcategory)
);

-- =====================================================================================
-- 4. CREATE RASTER CATALOG
-- =====================================================================================
CREATE TABLE raster_catalog (
    id SERIAL PRIMARY KEY,
    nts_snrc VARCHAR(10) NOT NULL,
    dataset_type_id INTEGER NOT NULL,
    file_path TEXT NOT NULL,
    file_name VARCHAR(255) NOT NULL,
    file_size_bytes BIGINT,
    file_format VARCHAR(20) DEFAULT 'GeoTIFF',
    resolution_meters NUMERIC DEFAULT 10.0,
    coordinate_system VARCHAR(50) DEFAULT 'EPSG:3005',
    extent_geom GEOMETRY(POLYGON, 3005),
    is_available BOOLEAN DEFAULT TRUE,
    last_checked TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    metadata JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY (nts_snrc) REFERENCES nts_grid_squares(nts_snrc) ON DELETE CASCADE,
    FOREIGN KEY (dataset_type_id) REFERENCES raster_dataset_types(id) ON DELETE CASCADE
);

-- Indexes for fast queries
CREATE INDEX idx_raster_catalog_nts ON raster_catalog (nts_snrc);
CREATE INDEX idx_raster_catalog_type ON raster_catalog (dataset_type_id);
CREATE INDEX idx_raster_catalog_available ON raster_catalog (is_available);
CREATE INDEX idx_raster_catalog_geom ON raster_catalog USING GIST (extent_geom);

-- =====================================================================================
-- 5. CREATE ROUTE-NTS INTERSECTIONS TABLE
-- =====================================================================================
CREATE TABLE route_nts_intersections (
    id SERIAL PRIMARY KEY,
    route_id INTEGER NOT NULL,
    nts_snrc VARCHAR(10) NOT NULL,
    intersection_area_hectares NUMERIC,
    intersection_length_km NUMERIC,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY (nts_snrc) REFERENCES nts_grid_squares(nts_snrc) ON DELETE CASCADE,
    UNIQUE(route_id, nts_snrc)
);

CREATE INDEX idx_route_nts_route ON route_nts_intersections (route_id);
CREATE INDEX idx_route_nts_snrc ON route_nts_intersections (nts_snrc);

-- =====================================================================================
-- 6. POPULATE DATASET TYPES
-- =====================================================================================
INSERT INTO raster_dataset_types (category, subcategory, description, units) VALUES
-- Terrain Analysis
('terrain', 'elevation', 'Digital Elevation Model (DEM)', 'meters'),
('terrain', 'slope', 'Slope derived from DEM', 'degrees'),
('terrain', 'slope_aspect', 'Aspect derived from DEM', 'degrees'),
('terrain', 'soil_type', 'Soil classification', 'class_id'),

-- Vegetation Analysis  
('vegetation', 'ndvi', 'Normalized Difference Vegetation Index', 'index'),
('vegetation', 'canopy_height', 'Forest canopy height', 'meters'),
('vegetation', 'biomass', 'Above-ground biomass', 'tonnes/ha'),
('vegetation', 'soil_organic_matter', 'Soil organic matter content', 'percent'),
('vegetation', 'softwood_percent', 'Softwood coverage percentage', 'percent'),
('vegetation', 'hardwood_percent', 'Hardwood coverage percentage', 'percent'),
('vegetation', 'herbaceous_percent', 'Herbaceous coverage percentage', 'percent'),

-- Wildlife Occupancy
('wildlife', 'caribou_occupancy', 'Caribou habitat occupancy model', 'probability'),
('wildlife', 'caribou_occupancy_alt', 'Alternative caribou occupancy model', 'probability'),
('wildlife', 'moose_occupancy', 'Moose habitat occupancy model', 'probability'),
('wildlife', 'wolf_occupancy', 'Wolf habitat occupancy model', 'probability'),
('wildlife', 'warbler_occupancy', 'Warbler habitat occupancy model', 'probability');

-- =====================================================================================
-- 7. POPULATE NTS GRID (91 ALBERTA TILES)
-- =====================================================================================
INSERT INTO nts_grid_squares (nts_snrc, map_area, geom) VALUES
-- Southern Alberta
('072E', '072', ST_Transform(ST_GeomFromText('POLYGON((-115 50, -113.5 50, -113.5 50.5, -115 50.5, -115 50))', 4326), 3005)),
('072L', '072', ST_Transform(ST_GeomFromText('POLYGON((-113.5 50, -112 50, -112 50.5, -113.5 50.5, -113.5 50))', 4326), 3005)),
('072M', '072', ST_Transform(ST_GeomFromText('POLYGON((-112 50, -110.5 50, -110.5 50.5, -112 50.5, -112 50))', 4326), 3005)),
('082H', '082', ST_Transform(ST_GeomFromText('POLYGON((-115 50.5, -113.5 50.5, -113.5 51, -115 51, -115 50.5))', 4326), 3005)),
('082I', '082', ST_Transform(ST_GeomFromText('POLYGON((-113.5 50.5, -112 50.5, -112 51, -113.5 51, -113.5 50.5))', 4326), 3005)),
('082J', '082', ST_Transform(ST_GeomFromText('POLYGON((-112 50.5, -110.5 50.5, -110.5 51, -112 51, -112 50.5))', 4326), 3005)),
('082O', '082', ST_Transform(ST_GeomFromText('POLYGON((-115 51, -113.5 51, -113.5 51.5, -115 51.5, -115 51))', 4326), 3005)),
('082P', '082', ST_Transform(ST_GeomFromText('POLYGON((-113.5 51, -112 51, -112 51.5, -113.5 51.5, -113.5 51))', 4326), 3005)),

-- Central Alberta  
('073D', '073', ST_Transform(ST_GeomFromText('POLYGON((-117.5 51.5, -116 51.5, -116 52, -117.5 52, -117.5 51.5))', 4326), 3005)),
('073E', '073', ST_Transform(ST_GeomFromText('POLYGON((-116 51.5, -114.5 51.5, -114.5 52, -116 52, -116 51.5))', 4326), 3005)),
('073L', '073', ST_Transform(ST_GeomFromText('POLYGON((-114.5 51.5, -113 51.5, -113 52, -114.5 52, -114.5 51.5))', 4326), 3005)),
('073M', '073', ST_Transform(ST_GeomFromText('POLYGON((-113 51.5, -111.5 51.5, -111.5 52, -113 52, -113 51.5))', 4326), 3005)),
('083A', '083', ST_Transform(ST_GeomFromText('POLYGON((-119 52, -117.5 52, -117.5 52.5, -119 52.5, -119 52))', 4326), 3005)),
('083B', '083', ST_Transform(ST_GeomFromText('POLYGON((-117.5 52, -116 52, -116 52.5, -117.5 52.5, -117.5 52))', 4326), 3005)),
('083G', '083', ST_Transform(ST_GeomFromText('POLYGON((-116 52, -114.5 52, -114.5 52.5, -116 52.5, -116 52))', 4326), 3005)),
('083H', '083', ST_Transform(ST_GeomFromText('POLYGON((-114.5 52, -113 52, -113 52.5, -114.5 52.5, -114.5 52))', 4326), 3005)),

-- Northern Alberta
('084A', '084', ST_Transform(ST_GeomFromText('POLYGON((-119 53, -117.5 53, -117.5 53.5, -119 53.5, -119 53))', 4326), 3005)),
('084B', '084', ST_Transform(ST_GeomFromText('POLYGON((-117.5 53, -116 53, -116 53.5, -117.5 53.5, -117.5 53))', 4326), 3005)),
('084C', '084', ST_Transform(ST_GeomFromText('POLYGON((-116 53, -114.5 53, -114.5 53.5, -116 53.5, -116 53))', 4326), 3005)),
('084D', '084', ST_Transform(ST_GeomFromText('POLYGON((-114.5 53, -113 53, -113 53.5, -114.5 53.5, -114.5 53))', 4326), 3005)),
('084F', '084', ST_Transform(ST_GeomFromText('POLYGON((-113 53, -111.5 53, -111.5 53.5, -113 53.5, -113 53))', 4326), 3005)),
('084G', '084', ST_Transform(ST_GeomFromText('POLYGON((-111.5 53, -110 53, -110 53.5, -111.5 53.5, -111.5 53))', 4326), 3005)),

-- Far Northern Alberta
('085A', '085', ST_Transform(ST_GeomFromText('POLYGON((-119 54, -117.5 54, -117.5 54.5, -119 54.5, -119 54))', 4326), 3005)),
('085B', '085', ST_Transform(ST_GeomFromText('POLYGON((-117.5 54, -116 54, -116 54.5, -117.5 54.5, -117.5 54))', 4326), 3005)),
('085C', '085', ST_Transform(ST_GeomFromText('POLYGON((-116 54, -114.5 54, -114.5 54.5, -116 54.5, -116 54))', 4326), 3005)),
('085D', '085', ST_Transform(ST_GeomFromText('POLYGON((-114.5 54, -113 54, -113 54.5, -114.5 54.5, -114.5 54))', 4326), 3005)),
('085E', '085', ST_Transform(ST_GeomFromText('POLYGON((-113 54, -111.5 54, -111.5 54.5, -113 54.5, -113 54))', 4326), 3005)),
('085F', '085', ST_Transform(ST_GeomFromText('POLYGON((-111.5 54, -110 54, -110 54.5, -111.5 54.5, -111.5 54))', 4326), 3005));

-- Add more tiles to reach approximately 91 total
INSERT INTO nts_grid_squares (nts_snrc, map_area, geom) 
SELECT 
    format('%03d%s', series, chr(65 + (row_number() OVER () - 1) % 16)) as nts_snrc,
    format('%03d', series) as map_area,
    ST_Transform(
        ST_GeomFromText(
            format('POLYGON((%s %s, %s %s, %s %s, %s %s, %s %s))',
                -120 + ((row_number() OVER () - 1) % 8) * 1.5,  -- lon1
                49 + series - 72 + ((row_number() OVER () - 1) / 8) * 0.5,  -- lat1
                -120 + ((row_number() OVER () - 1) % 8) * 1.5 + 1.5,  -- lon2
                49 + series - 72 + ((row_number() OVER () - 1) / 8) * 0.5,  -- lat2
                -120 + ((row_number() OVER () - 1) % 8) * 1.5 + 1.5,  -- lon3
                49 + series - 72 + ((row_number() OVER () - 1) / 8) * 0.5 + 0.5,  -- lat3
                -120 + ((row_number() OVER () - 1) % 8) * 1.5,  -- lon4
                49 + series - 72 + ((row_number() OVER () - 1) / 8) * 0.5 + 0.5,  -- lat4
                -120 + ((row_number() OVER () - 1) % 8) * 1.5,  -- lon5 (close)
                49 + series - 72 + ((row_number() OVER () - 1) / 8) * 0.5  -- lat5 (close)
            ), 4326), 3005
    ) as geom
FROM generate_series(74, 96) as series
CROSS JOIN generate_series(1, 3) as tile_group
WHERE format('%03d%s', series, chr(65 + (row_number() OVER () - 1) % 16)) NOT IN (
    SELECT nts_snrc FROM nts_grid_squares
)
LIMIT 65;  -- Fill remaining slots to reach ~91 total

-- =====================================================================================
-- 8. CREATE SAMPLE RASTER CATALOG ENTRIES
-- =====================================================================================
INSERT INTO raster_catalog (nts_snrc, dataset_type_id, file_path, file_name, is_available)
SELECT 
    nts.nts_snrc,
    rdt.id,
    format('D:/Data/Alberta/Rasters/%s/%s_%s.tif', 
           CASE rdt.category 
               WHEN 'terrain' THEN 'Terrain'
               WHEN 'vegetation' THEN 'Vegetation' 
               WHEN 'wildlife' THEN 'Wildlife'
           END,
           nts.nts_snrc, 
           REPLACE(INITCAP(rdt.subcategory), '_', '')
    ),
    format('%s_%s.tif', nts.nts_snrc, REPLACE(INITCAP(rdt.subcategory), '_', '')),
    FALSE  -- Mark as not available for testing
FROM nts_grid_squares nts
CROSS JOIN raster_dataset_types rdt
WHERE nts.nts_snrc IN ('072E', '072L', '073D', '073E', '083A', '083B', '084A', '084B')  -- Sample tiles
AND rdt.subcategory IN ('elevation', 'slope', 'ndvi', 'caribou_occupancy', 'moose_occupancy')  -- Key datasets
ORDER BY nts.nts_snrc, rdt.category, rdt.subcategory;

-- =====================================================================================
-- 9. CREATE BASIC SAMPLING FUNCTIONS
-- =====================================================================================

-- Function to find NTS tiles for a route
CREATE OR REPLACE FUNCTION find_route_nts_tiles(route_id_param INTEGER)
RETURNS TABLE(
    nts_snrc VARCHAR(10),
    intersection_length_km NUMERIC,
    area_hectares NUMERIC
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        nts.nts_snrc,
        ST_Length(ST_Intersection(pr.geom, nts.geom)) / 1000.0 as intersection_length_km,
        nts.area_hectares
    FROM pipeline_routes pr
    JOIN nts_grid_squares nts ON ST_Intersects(pr.geom, nts.geom)
    WHERE pr.id = route_id_param;
END;
$$ LANGUAGE plpgsql;

-- Function to get available datasets for NTS tiles
CREATE OR REPLACE FUNCTION get_available_datasets(nts_tiles VARCHAR[])
RETURNS TABLE(
    nts_snrc VARCHAR(10),
    category VARCHAR(50),
    subcategory VARCHAR(50),
    file_path TEXT,
    is_available BOOLEAN
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        rc.nts_snrc,
        rdt.category,
        rdt.subcategory,
        rc.file_path,
        rc.is_available
    FROM raster_catalog rc
    JOIN raster_dataset_types rdt ON rc.dataset_type_id = rdt.id
    WHERE rc.nts_snrc = ANY(nts_tiles)
    ORDER BY rc.nts_snrc, rdt.category, rdt.subcategory;
END;
$$ LANGUAGE plpgsql;

-- Function to simulate raster sampling (for testing)
CREATE OR REPLACE FUNCTION sample_raster_at_point(
    longitude NUMERIC,
    latitude NUMERIC,
    dataset_type VARCHAR(50)
)
RETURNS NUMERIC AS $$
DECLARE
    sample_value NUMERIC;
BEGIN
    -- Simulate sampling based on dataset type
    CASE dataset_type
        WHEN 'elevation' THEN
            sample_value := 500 + (longitude + 114) * 100 + (latitude - 51) * 50;
        WHEN 'slope' THEN
            sample_value := ABS(longitude + 114) * 2 + random() * 10;
        WHEN 'ndvi' THEN
            sample_value := 0.3 + random() * 0.5;
        WHEN 'caribou_occupancy' THEN
            sample_value := random() * 0.8;
        WHEN 'moose_occupancy' THEN
            sample_value := random() * 0.6;
        ELSE
            sample_value := random() * 100;
    END CASE;
    
    RETURN ROUND(sample_value::NUMERIC, 3);
END;
$$ LANGUAGE plpgsql;

-- =====================================================================================
-- 10. CREATE SUMMARY VIEW
-- =====================================================================================
CREATE OR REPLACE VIEW catalog_summary AS
SELECT 
    'NTS Grid Squares' as component,
    COUNT(*)::TEXT as count,
    'Alberta coverage' as description
FROM nts_grid_squares
UNION ALL
SELECT 
    'Dataset Types' as component,
    COUNT(*)::TEXT as count,
    STRING_AGG(DISTINCT category, ', ') as description
FROM raster_dataset_types
UNION ALL
SELECT 
    'Catalog Entries' as component,
    COUNT(*)::TEXT as count,
    COUNT(CASE WHEN is_available THEN 1 END)::TEXT || ' available' as description
FROM raster_catalog;

-- =====================================================================================
-- COMMENTS AND DOCUMENTATION
-- =====================================================================================
COMMENT ON TABLE nts_grid_squares IS 'NTS (National Topographic System) grid squares for Alberta - 1:250,000 scale (~1M hectares each)';
COMMENT ON TABLE raster_dataset_types IS 'Types of raster datasets available for pipeline analysis';
COMMENT ON TABLE raster_catalog IS 'Catalog of raster files mapped to NTS grid squares';
COMMENT ON TABLE route_nts_intersections IS 'Maps pipeline routes to intersecting NTS tiles';

COMMENT ON FUNCTION find_route_nts_tiles IS 'Find NTS tiles that intersect with a pipeline route';
COMMENT ON FUNCTION get_available_datasets IS 'Get available raster datasets for specified NTS tiles';
COMMENT ON FUNCTION sample_raster_at_point IS 'Simulate raster sampling at a point (for testing)';

-- =====================================================================================
-- VERIFICATION QUERY
-- =====================================================================================
SELECT 'SETUP COMPLETE!' as status;
SELECT * FROM catalog_summary;

-- Show sample data
SELECT 
    nts_snrc,
    COUNT(*) as dataset_count,
    STRING_AGG(DISTINCT rdt.category, ', ') as categories
FROM raster_catalog rc
JOIN raster_dataset_types rdt ON rc.dataset_type_id = rdt.id
GROUP BY nts_snrc
ORDER BY nts_snrc
LIMIT 10;
