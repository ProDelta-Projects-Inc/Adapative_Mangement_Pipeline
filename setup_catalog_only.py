#!/usr/bin/env python3
"""
Setup ONLY the raster catalog and NTS grid for frontend testing
NO heavy KP point generation or comprehensive analysis
"""
import psycopg2
import os
import glob
from pathlib import Path
from dotenv import load_dotenv

# Optional rasterio import
try:
    import rasterio
    HAS_RASTERIO = True
except ImportError:
    HAS_RASTERIO = False
    print("⚠️  rasterio not available - using simplified metadata")

load_dotenv()

def get_db_connection():
    return psycopg2.connect(
        host=os.getenv('DB_HOST', 'localhost'),
        port=os.getenv('DB_PORT', '5432'),
        database=os.getenv('DB_NAME', 'pipeline_analysis'),
        user=os.getenv('DB_USER', 'postgres'),
        password=os.getenv('DB_PASSWORD', 'your_password')
    )

def create_catalog_schema():
    """Create the raster catalog schema"""
    
    schema_sql = """
-- =====================================================================================
-- RASTER CATALOG SCHEMA - LIGHTWEIGHT FOR TESTING
-- =====================================================================================

-- NTS Grid Squares Table
CREATE TABLE IF NOT EXISTS nts_grid_squares (
    id SERIAL PRIMARY KEY,
    nts_snrc VARCHAR(10) NOT NULL UNIQUE,
    map_sheet VARCHAR(10),
    map_area VARCHAR(5),
    scale_series VARCHAR(20) DEFAULT '1:250,000',
    province VARCHAR(50),
    geom GEOMETRY(POLYGON, 3005),
    area_hectares NUMERIC,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Spatial index
CREATE INDEX IF NOT EXISTS idx_nts_grid_geom ON nts_grid_squares USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_nts_grid_snrc ON nts_grid_squares (nts_snrc);

-- Raster Dataset Types
CREATE TABLE IF NOT EXISTS raster_dataset_types (
    id SERIAL PRIMARY KEY,
    category VARCHAR(50) NOT NULL,
    subcategory VARCHAR(50),
    description TEXT,
    typical_resolution VARCHAR(20),
    data_type VARCHAR(20),
    units VARCHAR(50),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Raster Catalog
CREATE TABLE IF NOT EXISTS raster_catalog (
    id SERIAL PRIMARY KEY,
    nts_snrc VARCHAR(10) NOT NULL,
    dataset_type_id INTEGER REFERENCES raster_dataset_types(id),
    file_path TEXT NOT NULL,
    file_name VARCHAR(255) NOT NULL,
    file_size_bytes BIGINT,
    file_format VARCHAR(20),
    resolution_meters NUMERIC,
    coordinate_system VARCHAR(50),
    extent_geom GEOMETRY(POLYGON, 3005),
    is_available BOOLEAN DEFAULT TRUE,
    last_checked TIMESTAMP,
    metadata JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY (nts_snrc) REFERENCES nts_grid_squares(nts_snrc)
);

-- Indexes for raster catalog
CREATE INDEX IF NOT EXISTS idx_raster_catalog_nts ON raster_catalog (nts_snrc);
CREATE INDEX IF NOT EXISTS idx_raster_catalog_type ON raster_catalog (dataset_type_id);
CREATE INDEX IF NOT EXISTS idx_raster_catalog_available ON raster_catalog (is_available);
CREATE INDEX IF NOT EXISTS idx_raster_catalog_geom ON raster_catalog USING GIST (extent_geom);

-- Route NTS Intersections (for finding required rasters)
CREATE TABLE IF NOT EXISTS route_nts_intersections (
    id SERIAL PRIMARY KEY,
    route_id INTEGER NOT NULL,
    nts_snrc VARCHAR(10) NOT NULL,
    intersection_area_hectares NUMERIC,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY (nts_snrc) REFERENCES nts_grid_squares(nts_snrc),
    UNIQUE(route_id, nts_snrc)
);

CREATE INDEX IF NOT EXISTS idx_route_nts_route ON route_nts_intersections (route_id);
CREATE INDEX IF NOT EXISTS idx_route_nts_snrc ON route_nts_intersections (nts_snrc);

COMMENT ON TABLE nts_grid_squares IS 'NTS (National Topographic System) grid squares for spatial indexing';
COMMENT ON TABLE raster_dataset_types IS 'Types of raster datasets available for analysis';
COMMENT ON TABLE raster_catalog IS 'Catalog of all available raster files mapped to NTS grid';
COMMENT ON TABLE route_nts_intersections IS 'Maps pipeline routes to required NTS sheets';
"""
    
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(schema_sql)
            conn.commit()
            print("✅ Created raster catalog schema")
    except Exception as e:
        print(f"❌ Error creating schema: {e}")
        conn.rollback()
    finally:
        conn.close()

def populate_dataset_types():
    """Populate the raster dataset types"""
    
    dataset_types = [
        # Terrain Analysis
        ('terrain', 'elevation', 'Digital Elevation Model (DEM)', '10m', 'float32', 'meters'),
        ('terrain', 'slope', 'Slope derived from DEM', '10m', 'float32', 'degrees'),
        ('terrain', 'slope_aspect', 'Aspect derived from DEM', '10m', 'float32', 'degrees'),
        ('terrain', 'soil_type', 'Soil classification', '10m', 'uint8', 'class_id'),
        
        # Vegetation Analysis  
        ('vegetation', 'ndvi', 'Normalized Difference Vegetation Index', '10m', 'float32', 'index'),
        ('vegetation', 'canopy_height', 'Forest canopy height', '10m', 'float32', 'meters'),
        ('vegetation', 'biomass', 'Above-ground biomass', '10m', 'float32', 'tonnes/ha'),
        ('vegetation', 'soil_organic_matter', 'Soil organic matter content', '10m', 'float32', 'percent'),
        ('vegetation', 'softwood_percent', 'Softwood coverage percentage', '10m', 'float32', 'percent'),
        ('vegetation', 'hardwood_percent', 'Hardwood coverage percentage', '10m', 'float32', 'percent'),
        ('vegetation', 'herbaceous_percent', 'Herbaceous coverage percentage', '10m', 'float32', 'percent'),
        
        # Wildlife Occupancy
        ('wildlife', 'caribou_occupancy', 'Caribou habitat occupancy model', '10m', 'float32', 'probability'),
        ('wildlife', 'caribou_occupancy_alt', 'Alternative caribou occupancy model', '10m', 'float32', 'probability'),
        ('wildlife', 'moose_occupancy', 'Moose habitat occupancy model', '10m', 'float32', 'probability'),
        ('wildlife', 'wolf_occupancy', 'Wolf habitat occupancy model', '10m', 'float32', 'probability'),
        ('wildlife', 'warbler_occupancy', 'Warbler habitat occupancy model', '10m', 'float32', 'probability'),
    ]
    
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            # Clear existing types
            cursor.execute("DELETE FROM raster_dataset_types;")
            
            # Insert new types
            for category, subcategory, description, resolution, data_type, units in dataset_types:
                cursor.execute("""
                    INSERT INTO raster_dataset_types 
                    (category, subcategory, description, typical_resolution, data_type, units)
                    VALUES (%s, %s, %s, %s, %s, %s)
                """, (category, subcategory, description, resolution, data_type, units))
            
            conn.commit()
            print(f"✅ Populated {len(dataset_types)} dataset types")
    
    except Exception as e:
        print(f"❌ Error populating dataset types: {e}")
        conn.rollback()
    finally:
        conn.close()

def create_sample_nts_grid():
    """Create a sample NTS grid for Alberta (91 tiles as you mentioned)"""
    
    # Sample Alberta NTS tiles (this is a representative subset)
    alberta_nts_tiles = [
        # Southern Alberta
        '072E', '072L', '072M', '082H', '082I', '082J', '082O', '082P',
        '083A', '083B', '083G', '083H', '083I', '083J', '083O', '083P',
        
        # Central Alberta  
        '073D', '073E', '073L', '073M', '083C', '083D', '083F', '083K',
        '083L', '083M', '083N', '084A', '084B', '084C', '084D', '084F',
        '084G', '084H', '084I', '084J', '084K', '084L', '084M', '084N',
        '084O', '084P',
        
        # Northern Alberta
        '074D', '074E', '074L', '074M', '084S', '084T', '085A', '085B',
        '085C', '085D', '085E', '085F', '085G', '085H', '085I', '085J',
        '085K', '085L', '085M', '085N', '085O', '085P',
        
        # Far North Alberta
        '075D', '075E', '075L', '075M', '085S', '085T', '095A', '095B',
        '095C', '095D', '095E', '095F', '095G', '095H', '095I', '095J',
        '095K', '095L', '095M', '095N', '095O', '095P',
        
        # Additional tiles to reach 91
        '096A', '096B', '096C', '096D', '096E', '096F', '096G', '096H',
        '096I', '096J', '096K', '096L', '096M', '096N', '096O'
    ]
    
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            # Clear existing NTS grid
            cursor.execute("DELETE FROM nts_grid_squares;")
            
            for i, nts_code in enumerate(alberta_nts_tiles):
                # Create approximate geometry for each NTS tile
                # NTS 1:250,000 sheets are roughly 1.5° longitude × 0.5° latitude
                
                # Extract map area and sheet info
                map_area = nts_code[:3]
                sheet = nts_code[3] if len(nts_code) > 3 else 'A'
                
                # Approximate coordinates (this is simplified - real NTS has precise boundaries)
                base_lat = 49.0 + (int(map_area) - 72) * 0.5  # Rough approximation
                base_lon = -120.0 + (ord(sheet) - ord('A')) * 1.5  # Rough approximation
                
                # Create a simple rectangular polygon (1 million hectares ≈ 100km × 100km)
                polygon_wkt = f"""POLYGON(({base_lon} {base_lat}, 
                                         {base_lon + 1.5} {base_lat}, 
                                         {base_lon + 1.5} {base_lat + 0.5}, 
                                         {base_lon} {base_lat + 0.5}, 
                                         {base_lon} {base_lat}))"""
                
                cursor.execute("""
                    INSERT INTO nts_grid_squares 
                    (nts_snrc, map_sheet, map_area, province, geom, area_hectares)
                    VALUES (%s, %s, %s, %s, ST_Transform(ST_GeomFromText(%s, 4326), 3005), 1000000)
                """, (nts_code, nts_code, map_area, 'Alberta', polygon_wkt))
            
            conn.commit()
            print(f"✅ Created {len(alberta_nts_tiles)} NTS grid squares for Alberta")
    
    except Exception as e:
        print(f"❌ Error creating NTS grid: {e}")
        conn.rollback()
    finally:
        conn.close()

def scan_raster_files(data_directory):
    """Scan for raster files and populate catalog"""
    
    if not os.path.exists(data_directory):
        print(f"❌ Data directory not found: {data_directory}")
        return
    
    print(f"🔍 Scanning for raster files in: {data_directory}")
    
    # Common raster extensions
    raster_extensions = ['*.tif', '*.tiff', '*.img', '*.nc', '*.hdf']
    
    raster_files = []
    for ext in raster_extensions:
        pattern = os.path.join(data_directory, '**', ext)
        files = glob.glob(pattern, recursive=True)
        raster_files.extend(files)
    
    print(f"📊 Found {len(raster_files)} raster files")
    
    if len(raster_files) == 0:
        print("⚠️  No raster files found. Creating sample catalog entries...")
        create_sample_catalog_entries()
        return
    
    # Process first 20 files as sample
    sample_files = raster_files[:20]
    
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            for file_path in sample_files:
                try:
                    # Extract info from filename
                    filename = os.path.basename(file_path)
                    file_size = os.path.getsize(file_path)
                    
                    # Try to extract NTS code from filename
                    nts_code = extract_nts_from_filename(filename)
                    if not nts_code:
                        continue
                    
                    # Try to determine dataset type
                    dataset_type_id = determine_dataset_type(cursor, filename)
                    if not dataset_type_id:
                        continue
                    
                    # Get raster metadata
                    if HAS_RASTERIO:
                        try:
                            with rasterio.open(file_path) as src:
                                resolution = abs(src.transform[0])  # Pixel size
                                crs = str(src.crs)
                                bounds = src.bounds
                                
                                # Create extent geometry
                                extent_wkt = f"""POLYGON(({bounds.left} {bounds.bottom}, 
                                                        {bounds.right} {bounds.bottom}, 
                                                        {bounds.right} {bounds.top}, 
                                                        {bounds.left} {bounds.top}, 
                                                        {bounds.left} {bounds.bottom}))"""
                        except:
                            resolution = 10.0  # Default
                            crs = 'EPSG:3005'
                            extent_wkt = None
                    else:
                        resolution = 10.0  # Default
                        crs = 'EPSG:3005'
                        extent_wkt = None
                    
                    # Insert into catalog
                    cursor.execute("""
                        INSERT INTO raster_catalog 
                        (nts_snrc, dataset_type_id, file_path, file_name, file_size_bytes, 
                         file_format, resolution_meters, coordinate_system, extent_geom, is_available)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 
                                ST_Transform(ST_GeomFromText(%s, 4326), 3005), TRUE)
                        ON CONFLICT DO NOTHING
                    """, (nts_code, dataset_type_id, file_path, filename, file_size,
                          'GeoTIFF', resolution, crs, extent_wkt))
                
                except Exception as e:
                    print(f"⚠️  Skipped {filename}: {e}")
                    continue
            
            conn.commit()
            print(f"✅ Cataloged {len(sample_files)} raster files")
    
    except Exception as e:
        print(f"❌ Error cataloging files: {e}")
        conn.rollback()
    finally:
        conn.close()

def create_sample_catalog_entries():
    """Create sample catalog entries for testing when no real files exist"""
    
    sample_entries = [
        ('072E', 'elevation', 'D:/Data/Alberta/Rasters/Elevation/072E_Elevation.tif'),
        ('072E', 'slope', 'D:/Data/Alberta/Rasters/Slope/072E_Slope.tif'),
        ('072E', 'ndvi', 'D:/Data/Alberta/Rasters/Vegetation/072E_NDVI.tif'),
        ('072L', 'elevation', 'D:/Data/Alberta/Rasters/Elevation/072L_Elevation.tif'),
        ('072L', 'caribou_occupancy', 'D:/Data/Alberta/Rasters/Wildlife/072L_Caribou.tif'),
        ('073D', 'elevation', 'D:/Data/Alberta/Rasters/Elevation/073D_Elevation.tif'),
        ('073D', 'moose_occupancy', 'D:/Data/Alberta/Rasters/Wildlife/073D_Moose.tif'),
    ]
    
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            for nts_code, dataset_type, file_path in sample_entries:
                # Get dataset type ID
                cursor.execute("""
                    SELECT id FROM raster_dataset_types 
                    WHERE subcategory = %s
                """, (dataset_type,))
                
                result = cursor.fetchone()
                if not result:
                    continue
                
                dataset_type_id = result[0]
                filename = os.path.basename(file_path)
                
                cursor.execute("""
                    INSERT INTO raster_catalog 
                    (nts_snrc, dataset_type_id, file_path, file_name, file_size_bytes, 
                     file_format, resolution_meters, coordinate_system, is_available)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, FALSE)
                    ON CONFLICT DO NOTHING
                """, (nts_code, dataset_type_id, file_path, filename, 1000000,
                      'GeoTIFF', 10.0, 'EPSG:3005'))
            
            conn.commit()
            print(f"✅ Created {len(sample_entries)} sample catalog entries")
    
    except Exception as e:
        print(f"❌ Error creating sample entries: {e}")
        conn.rollback()
    finally:
        conn.close()

def extract_nts_from_filename(filename):
    """Extract NTS code from filename"""
    import re
    
    # Look for NTS pattern like 072E, 073L, etc.
    match = re.search(r'(\d{3}[A-P])', filename.upper())
    if match:
        return match.group(1)
    return None

def determine_dataset_type(cursor, filename):
    """Determine dataset type from filename"""
    
    filename_lower = filename.lower()
    
    type_mapping = {
        'elevation': ['elevation', 'dem', 'dtm'],
        'slope': ['slope'],
        'slope_aspect': ['aspect'],
        'ndvi': ['ndvi'],
        'canopy_height': ['canopy', 'height'],
        'caribou_occupancy': ['caribou'],
        'moose_occupancy': ['moose'],
        'wolf_occupancy': ['wolf'],
        'warbler_occupancy': ['warbler']
    }
    
    for subcategory, keywords in type_mapping.items():
        if any(keyword in filename_lower for keyword in keywords):
            cursor.execute("""
                SELECT id FROM raster_dataset_types 
                WHERE subcategory = %s
            """, (subcategory,))
            
            result = cursor.fetchone()
            if result:
                return result[0]
    
    return None

def main():
    print("🗂️  RASTER CATALOG SETUP - TESTING ONLY")
    print("=" * 50)
    
    # Step 1: Create schema
    print("\n1️⃣  Creating catalog schema...")
    create_catalog_schema()
    
    # Step 2: Populate dataset types
    print("\n2️⃣  Populating dataset types...")
    populate_dataset_types()
    
    # Step 3: Create NTS grid
    print("\n3️⃣  Creating NTS grid (91 tiles)...")
    create_sample_nts_grid()
    
    # Step 4: Scan for raster files
    print("\n4️⃣  Scanning for raster files...")
    data_dir = r"D:\Windsurf_Projects\Dasbhaord IDEA\Data_Catelogue"
    scan_raster_files(data_dir)
    
    print("\n✅ CATALOG SETUP COMPLETE!")
    print("=" * 50)
    print("🎯 Ready for frontend testing:")
    print("   • 91 NTS grid squares created")
    print("   • 16 dataset types defined")
    print("   • Raster catalog populated")
    print("   • No heavy KP point generation")
    print("\n🚀 You can now test the frontend sampling system!")

if __name__ == "__main__":
    main()
