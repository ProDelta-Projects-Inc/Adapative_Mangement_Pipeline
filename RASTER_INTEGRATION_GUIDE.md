# Real Raster Data Integration Guide

## Overview
This guide explains how to integrate real DEM, slope, and aspect raster data with the pipeline terrain analysis system.

## Current Implementation

### ✅ What's Ready
- **Proper Foreign Key Relationships**: The new function correctly links to `pipeline_kp_points` table
- **Project/Route/KP Point IDs**: All properly sourced from `pipeline_kp_points` table
- **Function Structure**: Ready to accept real raster sampling
- **Fallback System**: Uses coordinate-based estimation when rasters unavailable

### 🔧 What Needs Raster Integration

## Raster Data Integration Options

### Option 1: PostGIS Raster Tables (Recommended)
Load your raster files directly into PostGIS for optimal performance.

#### Step 1: Load Rasters into PostGIS
```bash
# Load DEM raster
raster2pgsql -s 3156 -I -C -M -F -t 256x256 /path/to/dem_10m.tif dem_raster_table | psql -d your_database

# Load slope raster  
raster2pgsql -s 3156 -I -C -M -F -t 256x256 /path/to/slope_10m.tif slope_raster_table | psql -d your_database

# Load aspect raster
raster2pgsql -s 3156 -I -C -M -F -t 256x256 /path/to/aspect_10m.tif aspect_raster_table | psql -d your_database
```

#### Step 2: Update Function for PostGIS Raster Sampling
In `real_raster_terrain_sampling.sql`, uncomment and modify this section:

```sql
-- Sample elevation from DEM raster
SELECT ST_Value(rast, point_geom_albers) INTO elevation_value
FROM dem_raster_table 
WHERE ST_Intersects(rast, point_geom_albers)
LIMIT 1;

-- Sample slope from slope raster
SELECT ST_Value(rast, point_geom_albers) INTO slope_degrees_value
FROM slope_raster_table 
WHERE ST_Intersects(rast, point_geom_albers)
LIMIT 1;

-- Sample aspect from aspect raster
SELECT ST_Value(rast, point_geom_albers) INTO aspect_value
FROM aspect_raster_table 
WHERE ST_Intersects(rast, point_geom_albers)
LIMIT 1;
```

### Option 2: External File Sampling
Keep raster files external and sample via GDAL.

#### Requirements
- PostGIS with GDAL support
- Raster files accessible to PostgreSQL server

#### Update Function for External File Sampling
```sql
-- Sample elevation from external DEM file
SELECT ST_Value(
    ST_FromGDALRaster('/path/to/dem/073e_dem_10m.tif'),
    point_geom_albers
) INTO elevation_value;
```

### Option 3: Raster Catalog System
Use the existing raster catalog system for organized raster management.

#### Step 1: Populate Raster Catalog
```bash
python populate_raster_catalog.py
```

#### Step 2: Use Catalog-Based Sampling
```sql
-- Get raster file path from catalog
SELECT file_path INTO raster_file_path
FROM raster_catalog rc
JOIN raster_dataset_types rdt ON rc.dataset_type_id = rdt.id
WHERE rdt.dataset_name = 'elevation'
AND ST_Intersects(rc.extent_geom, point_geom_albers)
LIMIT 1;

-- Sample from cataloged raster
SELECT ST_Value(
    ST_FromGDALRaster(raster_file_path),
    point_geom_albers
) INTO elevation_value;
```

## Data Requirements

### Coordinate System
- **Input Rasters**: Should be in EPSG:3156 (NAD83 CSRS UTM Zone 9N) to match KP points
- **KP Points**: Already in correct coordinate system (`geom_albers` column)

### Raster Specifications
- **Resolution**: 10m (to match system requirements)
- **Coverage**: Must cover pipeline route extent
- **Format**: GeoTIFF recommended
- **Nodata**: Properly defined nodata values

### Expected File Structure
```
/raster_data/
├── elevation/
│   ├── 073e_dem_10m.tif
│   ├── 073f_dem_10m.tif
│   └── ...
├── slope/
│   ├── 073e_slope_10m.tif
│   ├── 073f_slope_10m.tif
│   └── ...
└── aspect/
    ├── 073e_aspect_10m.tif
    ├── 073f_aspect_10m.tif
    └── ...
```

## Implementation Steps

### 1. Prepare Raster Data
- Ensure rasters are in EPSG:3156
- Verify 10m resolution
- Check coverage of pipeline routes
- Set proper nodata values

### 2. Choose Integration Method
- **PostGIS Raster**: Best performance, requires database storage
- **External Files**: Simpler setup, requires file system access
- **Catalog System**: Most organized, requires catalog setup

### 3. Update Function
- Modify `real_raster_terrain_sampling.sql`
- Uncomment appropriate sampling method
- Update file paths/table names
- Test with small dataset first

### 4. Deploy and Test
```sql
-- Deploy the function
\i real_raster_terrain_sampling.sql

-- Test with a route
SELECT * FROM genesis_terrain_sampling_analysis(4, 10.0);

-- Verify results
SELECT * FROM get_terrain_analysis_with_kp_details(4) LIMIT 10;
```

## Validation and Quality Control

### Check Data Quality
```sql
-- Check for null values
SELECT 
    COUNT(*) as total_points,
    COUNT(elevation_m) as elevation_samples,
    COUNT(slope_degrees) as slope_samples,
    COUNT(slope_aspect_degrees) as aspect_samples,
    ROUND(AVG(elevation_m), 2) as avg_elevation,
    ROUND(AVG(slope_degrees), 2) as avg_slope
FROM pipeline_terrain_analysis 
WHERE route_id = 4;
```

### Verify Relationships
```sql
-- Ensure all terrain records have valid KP point references
SELECT 
    COUNT(*) as terrain_records,
    COUNT(kp.id) as valid_kp_references
FROM pipeline_terrain_analysis ta
LEFT JOIN pipeline_kp_points kp ON ta.kp_point_id = kp.id
WHERE ta.route_id = 4;
```

## Performance Optimization

### Indexes
```sql
-- Spatial indexes for raster tables (if using PostGIS raster)
CREATE INDEX idx_dem_raster_gist ON dem_raster_table USING GIST(ST_ConvexHull(rast));
CREATE INDEX idx_slope_raster_gist ON slope_raster_table USING GIST(ST_ConvexHull(rast));
CREATE INDEX idx_aspect_raster_gist ON aspect_raster_table USING GIST(ST_ConvexHull(rast));
```

### Batch Processing
- Process routes in chunks for large datasets
- Use progress notifications for long-running operations
- Consider parallel processing for multiple routes

## Troubleshooting

### Common Issues
1. **Coordinate System Mismatch**: Ensure rasters and KP points use same CRS
2. **Nodata Handling**: Check for proper nodata value handling
3. **File Permissions**: Ensure PostgreSQL can access raster files
4. **Memory Usage**: Large rasters may require memory optimization

### Debug Queries
```sql
-- Check coordinate systems
SELECT ST_SRID(geom_albers) FROM pipeline_kp_points LIMIT 1;
SELECT ST_SRID(rast) FROM dem_raster_table LIMIT 1;

-- Check raster coverage
SELECT ST_Extent(ST_ConvexHull(rast)) FROM dem_raster_table;
SELECT ST_Extent(geom_albers) FROM pipeline_kp_points WHERE route_id = 4;
```

## Next Steps

1. **Choose Integration Method**: Select PostGIS raster, external files, or catalog system
2. **Prepare Data**: Process and organize your raster files
3. **Update Function**: Modify the sampling code for your chosen method
4. **Test**: Run with a small dataset first
5. **Deploy**: Apply to production routes
6. **Monitor**: Check performance and data quality

## Support

For questions or issues:
1. Check the function logs: `RAISE NOTICE` statements provide detailed progress
2. Verify data relationships with the helper functions
3. Use the validation queries to check data quality
4. Review PostGIS raster documentation for advanced features
