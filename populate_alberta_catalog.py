#!/usr/bin/env python3
"""
Populate Alberta Raster Catalog
==============================
Specifically designed for your Alberta data structure:
- NTS GeoJSON with NTS_SNRC attribute
- Rasters organized in category folders (Elevation, Slope, Slope_Aspect)
- Naming pattern: {NTS_SNRC}_{Category}.{extension}

Usage:
    python populate_alberta_catalog.py --config db_config.json
"""

import os
import json
import argparse
import psycopg2
from psycopg2.extras import RealDictCursor
import rasterio
from rasterio.warp import transform_bounds
import re
from pathlib import Path
from typing import Dict, List, Optional

class AlbertaRasterCatalogPopulator:
    def __init__(self, db_config: Dict):
        """Initialize with database configuration"""
        self.db_config = db_config
        self.conn = None
        self.province_code = 'AB'
        self.base_path = r"D:\Windsurf_Projects\Dasbhaord IDEA\Data_Catelogue\Alberta"
        
    def connect_db(self):
        """Connect to PostgreSQL database"""
        try:
            self.conn = psycopg2.connect(**self.db_config)
            print("✅ Connected to PostgreSQL database")
        except Exception as e:
            print(f"❌ Database connection failed: {e}")
            raise
    
    def load_nts_geojson(self):
        """Load NTS grid from GeoJSON file"""
        geojson_path = os.path.join(self.base_path, "NTS_Grid_Alberta.geojson")
        
        if not os.path.exists(geojson_path):
            print(f"❌ NTS GeoJSON file not found: {geojson_path}")
            return False
            
        print(f"📂 Loading NTS grid from: {geojson_path}")
        
        try:
            import json
            with open(geojson_path, 'r') as f:
                geojson_data = json.load(f)
            
            features = geojson_data.get('features', [])
            print(f"📊 Found {len(features)} NTS grid squares")
            
            # Insert NTS grid squares
            with self.conn.cursor() as cur:
                for feature in features:
                    props = feature['properties']
                    geom = feature['geometry']
                    
                    # Convert geometry to WKT
                    geom_wkt = json.dumps(geom)
                    
                    cur.execute("""
                        INSERT INTO nts_grid_squares (
                            province_code, nts_snrc, name_eng, name_fra, area_ha,
                            genesis_llm_priority, caribou_sub_regional_plan, 
                            genesis_llm_model_idea, reporting_grid, geom, geom_wgs84
                        ) VALUES (
                            %s, %s, %s, %s, %s, %s, %s, %s, %s,
                            ST_GeomFromGeoJSON(%s),
                            ST_Transform(ST_GeomFromGeoJSON(%s), 4326)
                        ) ON CONFLICT (province_code, nts_snrc) DO UPDATE SET
                            name_eng = EXCLUDED.name_eng,
                            name_fra = EXCLUDED.name_fra,
                            area_ha = EXCLUDED.area_ha,
                            genesis_llm_priority = EXCLUDED.genesis_llm_priority,
                            caribou_sub_regional_plan = EXCLUDED.caribou_sub_regional_plan,
                            genesis_llm_model_idea = EXCLUDED.genesis_llm_model_idea,
                            reporting_grid = EXCLUDED.reporting_grid,
                            geom = EXCLUDED.geom,
                            geom_wgs84 = EXCLUDED.geom_wgs84
                    """, (
                        self.province_code,
                        props.get('NTS_SNRC'),
                        props.get('NAME_ENG'),
                        props.get('NOM_FRA'),
                        props.get('Area_Ha'),
                        props.get('Genesis_LLM_Priority'),
                        props.get('Caribou Sub Regional Plan'),
                        props.get('Genesis_LLM_Model_Idea'),
                        props.get('Reporting_Grid'),
                        geom_wkt,
                        geom_wkt
                    ))
                
                self.conn.commit()
                print(f"✅ Loaded {len(features)} NTS grid squares into database")
                return True
                
        except Exception as e:
            print(f"❌ Error loading NTS GeoJSON: {e}")
            self.conn.rollback()
            return False
    
    def extract_nts_from_filename(self, filename: str) -> Optional[str]:
        """
        Extract NTS_SNRC from filename
        Pattern: {NTS_SNRC}_{Category}.{extension}
        Examples: 073L_Elevation.tif, 074D_Slope.tiff
        """
        # Pattern for NTS sheet at start of filename
        match = re.match(r'^(\d{3}[A-P])_', filename.upper())
        if match:
            return match.group(1)
        return None
    
    def extract_category_from_path(self, file_path: str) -> Optional[str]:
        """Extract category from folder path"""
        path_parts = Path(file_path).parts
        
        # Look for category folders
        category_mapping = {
            'Elevation': 'elevation',
            'Slope': 'slope', 
            'Slope_Aspect': 'slope_aspect'
        }
        
        for part in path_parts:
            if part in category_mapping:
                return category_mapping[part]
        
        return None
    
    def get_category_id(self, category_name: str) -> Optional[int]:
        """Get category ID from database"""
        try:
            with self.conn.cursor() as cur:
                cur.execute(
                    "SELECT id FROM raster_categories WHERE category_name = %s",
                    (category_name,)
                )
                result = cur.fetchone()
                return result[0] if result else None
        except Exception as e:
            print(f"❌ Error getting category ID: {e}")
            return None
    
    def get_raster_metadata(self, file_path: str) -> Optional[Dict]:
        """Extract metadata from raster file"""
        try:
            with rasterio.open(file_path) as src:
                bounds = src.bounds
                crs = src.crs
                
                # Transform bounds to WGS84
                if crs and crs.to_epsg() != 4326:
                    bounds_4326 = transform_bounds(crs, 'EPSG:4326', *bounds)
                else:
                    bounds_4326 = bounds
                
                # Create extent polygon WKT
                extent_wkt = f"POLYGON(({bounds_4326[0]} {bounds_4326[1]}, {bounds_4326[2]} {bounds_4326[1]}, {bounds_4326[2]} {bounds_4326[3]}, {bounds_4326[0]} {bounds_4326[3]}, {bounds_4326[0]} {bounds_4326[1]}))"
                
                return {
                    'coordinate_system': crs.to_epsg() if crs and crs.to_epsg() else None,
                    'pixel_width': abs(src.transform[0]) if src.transform else None,
                    'pixel_height': abs(src.transform[4]) if src.transform else None,
                    'raster_width': src.width,
                    'raster_height': src.height,
                    'extent_wkt': extent_wkt,
                    'file_size_bytes': os.path.getsize(file_path)
                }
                
        except Exception as e:
            print(f"⚠️ Error reading raster metadata from {file_path}: {e}")
            return None
    
    def scan_raster_directories(self) -> List[Dict]:
        """Scan Alberta raster directories for files"""
        raster_base = os.path.join(self.base_path, "Rasters")
        raster_files = []
        
        if not os.path.exists(raster_base):
            print(f"❌ Raster directory not found: {raster_base}")
            return []
        
        print(f"🔍 Scanning raster directories in: {raster_base}")
        
        supported_extensions = ['.tif', '.tiff', '.img']
        
        for root, dirs, files in os.walk(raster_base):
            for file in files:
                if any(file.lower().endswith(ext) for ext in supported_extensions):
                    file_path = os.path.join(root, file)
                    
                    # Extract NTS and category
                    nts_snrc = self.extract_nts_from_filename(file)
                    category = self.extract_category_from_path(file_path)
                    
                    if nts_snrc and category:
                        raster_files.append({
                            'file_path': file_path,
                            'filename': file,
                            'nts_snrc': nts_snrc,
                            'category': category,
                            'file_extension': Path(file).suffix.lower()
                        })
                        print(f"  📄 Found: {file} -> NTS: {nts_snrc}, Category: {category}")
                    else:
                        print(f"  ⚠️ Skipped: {file} (NTS: {nts_snrc}, Category: {category})")
        
        print(f"✅ Found {len(raster_files)} raster files")
        return raster_files
    
    def insert_raster_record(self, raster_info: Dict, metadata: Dict) -> bool:
        """Insert raster record into catalog"""
        try:
            with self.conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO raster_catalog (
                        province_code, nts_snrc, category_id, file_path, file_name, file_extension,
                        file_size_bytes, coordinate_system, pixel_width, pixel_height,
                        raster_width, raster_height, extent_geom, is_available
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                        ST_GeomFromText(%s, 4326), %s
                    ) ON CONFLICT (province_code, nts_snrc, category_id) DO UPDATE SET
                        file_path = EXCLUDED.file_path,
                        file_name = EXCLUDED.file_name,
                        file_extension = EXCLUDED.file_extension,
                        file_size_bytes = EXCLUDED.file_size_bytes,
                        coordinate_system = EXCLUDED.coordinate_system,
                        pixel_width = EXCLUDED.pixel_width,
                        pixel_height = EXCLUDED.pixel_height,
                        raster_width = EXCLUDED.raster_width,
                        raster_height = EXCLUDED.raster_height,
                        extent_geom = EXCLUDED.extent_geom,
                        is_available = EXCLUDED.is_available,
                        updated_at = NOW()
                """, (
                    self.province_code,
                    raster_info['nts_snrc'],
                    raster_info['category_id'],
                    raster_info['file_path'],
                    raster_info['filename'],
                    raster_info['file_extension'],
                    metadata['file_size_bytes'],
                    metadata['coordinate_system'],
                    metadata['pixel_width'],
                    metadata['pixel_height'],
                    metadata['raster_width'],
                    metadata['raster_height'],
                    metadata['extent_wkt'],
                    True
                ))
                
            self.conn.commit()
            return True
            
        except Exception as e:
            print(f"❌ Error inserting raster record: {e}")
            self.conn.rollback()
            return False
    
    def populate_catalog(self):
        """Main function to populate Alberta raster catalog"""
        print("🚀 Starting Alberta raster catalog population...")
        
        # Step 1: Load NTS grid from GeoJSON
        if not self.load_nts_geojson():
            print("❌ Failed to load NTS grid, aborting")
            return
        
        # Step 2: Scan raster directories
        raster_files = self.scan_raster_directories()
        if not raster_files:
            print("❌ No raster files found")
            return
        
        # Step 3: Process each raster file
        success_count = 0
        error_count = 0
        
        for raster_info in raster_files:
            print(f"\n📊 Processing: {raster_info['filename']}")
            
            # Get category ID
            category_id = self.get_category_id(raster_info['category'])
            if not category_id:
                print(f"  ❌ Category '{raster_info['category']}' not found in database")
                error_count += 1
                continue
            
            raster_info['category_id'] = category_id
            
            # Extract raster metadata
            metadata = self.get_raster_metadata(raster_info['file_path'])
            if not metadata:
                print(f"  ❌ Could not read raster metadata")
                error_count += 1
                continue
            
            # Insert into catalog
            if self.insert_raster_record(raster_info, metadata):
                print(f"  ✅ Successfully cataloged")
                success_count += 1
            else:
                print(f"  ❌ Failed to insert into catalog")
                error_count += 1
        
        print(f"\n🎯 Alberta catalog population complete:")
        print(f"  ✅ Success: {success_count}")
        print(f"  ❌ Errors: {error_count}")
        
        # Show summary statistics
        self.show_summary_stats()
    
    def show_summary_stats(self):
        """Show summary statistics"""
        try:
            with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
                # NTS coverage
                cur.execute("SELECT * FROM v_nts_coverage_stats WHERE province_name = 'Alberta'")
                stats = cur.fetchone()
                
                if stats:
                    print(f"\n📈 Alberta Coverage Statistics:")
                    print(f"  📍 Total NTS Sheets: {stats['total_nts_sheets']}")
                    print(f"  📄 NTS with Rasters: {stats['nts_with_rasters']}")
                    print(f"  📊 Total Raster Files: {stats['total_raster_files']}")
                    print(f"  📈 Coverage: {stats['coverage_percent']}%")
                
                # Category breakdown
                cur.execute("""
                    SELECT rc.category_name, COUNT(*) as file_count
                    FROM raster_catalog r
                    JOIN raster_categories rc ON r.category_id = rc.id
                    WHERE r.province_code = 'AB' AND r.is_available = true
                    GROUP BY rc.category_name
                    ORDER BY rc.category_name
                """)
                
                categories = cur.fetchall()
                if categories:
                    print(f"\n📂 Files by Category:")
                    for cat in categories:
                        print(f"  📄 {cat['category_name']}: {cat['file_count']} files")
                        
        except Exception as e:
            print(f"⚠️ Error showing statistics: {e}")
    
    def close(self):
        """Close database connection"""
        if self.conn:
            self.conn.close()

def main():
    parser = argparse.ArgumentParser(description='Populate Alberta raster catalog')
    parser.add_argument('--config', required=True, help='JSON file with database configuration')
    
    args = parser.parse_args()
    
    # Load database configuration
    with open(args.config, 'r') as f:
        db_config = json.load(f)
    
    # Initialize and run populator
    populator = AlbertaRasterCatalogPopulator(db_config)
    
    try:
        populator.connect_db()
        populator.populate_catalog()
    finally:
        populator.close()

if __name__ == '__main__':
    main()

# Example database config file (db_config.json):
"""
{
    "host": "localhost",
    "port": 5432,
    "database": "pipeline_analysis",
    "user": "postgres",
    "password": "your_password"
}
"""

# Example usage:
# python populate_alberta_catalog.py --config db_config.json
