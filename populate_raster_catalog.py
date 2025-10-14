#!/usr/bin/env python3
"""
Populate Raster Catalog for Pipeline Analysis
============================================
This script scans directories for raster files organized by NTS squares
and populates the PostgreSQL raster catalog tables.

Usage:
    python populate_raster_catalog.py --raster-dir /path/to/rasters --db-config config.json
"""

import os
import json
import argparse
import psycopg2
from psycopg2.extras import RealDictCursor
from pathlib import Path
import rasterio
from rasterio.warp import calculate_default_transform, transform_bounds
import re
from typing import Dict, List, Tuple, Optional

class RasterCatalogPopulator:
    def __init__(self, db_config: Dict):
        """Initialize with database configuration"""
        self.db_config = db_config
        self.conn = None
        
    def connect_db(self):
        """Connect to PostgreSQL database"""
        try:
            self.conn = psycopg2.connect(**self.db_config)
            print("✅ Connected to PostgreSQL database")
        except Exception as e:
            print(f"❌ Database connection failed: {e}")
            raise
    
    def extract_nts_from_filename(self, filename: str) -> Optional[str]:
        """
        Extract NTS sheet identifier from filename
        Supports patterns like:
        - 092G_elevation.tif
        - elevation_092G.tif  
        - 092G15_ndvi.tif
        """
        # Pattern for NTS sheet (e.g., 092G, 093A15)
        nts_patterns = [
            r'(\d{3}[A-P]\d{0,2})',  # 092G or 092G15
            r'([A-P]\d{3})',         # Alternative format
        ]
        
        for pattern in nts_patterns:
            match = re.search(pattern, filename.upper())
            if match:
                nts_code = match.group(1)
                # Standardize to base NTS sheet (remove subdivision numbers)
                base_nts = re.match(r'(\d{3}[A-P])', nts_code)
                if base_nts:
                    return base_nts.group(1)
        
        return None
    
    def extract_dataset_type_from_filename(self, filename: str) -> Optional[str]:
        """Extract dataset type from filename"""
        filename_lower = filename.lower()
        
        # Dataset type mapping
        dataset_patterns = {
            'elevation': ['elevation', 'dem', 'dtm', 'elev'],
            'slope': ['slope'],
            'aspect': ['aspect'],
            'ndvi': ['ndvi', 'vegetation_index'],
            'canopy_height': ['canopy', 'chm', 'canopy_height'],
            'biomass': ['biomass', 'agb'],
            'soil_organic_matter': ['som', 'soil_organic', 'organic_matter'],
            'caribou_occupancy': ['caribou'],
            'moose_occupancy': ['moose'],
            'wolf_occupancy': ['wolf'],
        }
        
        for dataset_name, patterns in dataset_patterns.items():
            for pattern in patterns:
                if pattern in filename_lower:
                    return dataset_name
        
        return None
    
    def get_raster_metadata(self, file_path: str) -> Dict:
        """Extract metadata from raster file using rasterio"""
        try:
            with rasterio.open(file_path) as src:
                # Get bounds in original CRS
                bounds = src.bounds
                crs = src.crs
                
                # Transform bounds to WGS84 for storage
                if crs.to_epsg() != 4326:
                    bounds_4326 = transform_bounds(crs, 'EPSG:4326', *bounds)
                else:
                    bounds_4326 = bounds
                
                # Create extent polygon (WKT format)
                extent_wkt = f"POLYGON(({bounds_4326[0]} {bounds_4326[1]}, {bounds_4326[2]} {bounds_4326[1]}, {bounds_4326[2]} {bounds_4326[3]}, {bounds_4326[0]} {bounds_4326[3]}, {bounds_4326[0]} {bounds_4326[1]}))"
                
                metadata = {
                    'coordinate_system': crs.to_epsg() if crs.to_epsg() else 4326,
                    'pixel_width': abs(src.transform[0]),
                    'pixel_height': abs(src.transform[4]),
                    'raster_width': src.width,
                    'raster_height': src.height,
                    'extent_wkt': extent_wkt,
                    'file_size_bytes': os.path.getsize(file_path)
                }
                
                return metadata
                
        except Exception as e:
            print(f"⚠️ Error reading raster metadata from {file_path}: {e}")
            return None
    
    def get_dataset_type_id(self, dataset_name: str) -> Optional[int]:
        """Get dataset type ID from database"""
        try:
            with self.conn.cursor() as cur:
                cur.execute(
                    "SELECT id FROM raster_dataset_types WHERE dataset_name = %s",
                    (dataset_name,)
                )
                result = cur.fetchone()
                return result[0] if result else None
        except Exception as e:
            print(f"❌ Error getting dataset type ID: {e}")
            return None
    
    def insert_raster_record(self, nts_sheet: str, dataset_type_id: int, 
                           file_path: str, metadata: Dict) -> bool:
        """Insert raster record into catalog"""
        try:
            with self.conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO raster_catalog (
                        nts_sheet, dataset_type_id, file_path, file_name,
                        file_size_bytes, coordinate_system, pixel_width, pixel_height,
                        raster_width, raster_height, extent_geom, is_available
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 
                        ST_GeomFromText(%s, 4326), %s
                    ) ON CONFLICT (nts_sheet, dataset_type_id) DO UPDATE SET
                        file_path = EXCLUDED.file_path,
                        file_name = EXCLUDED.file_name,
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
                    nts_sheet, dataset_type_id, file_path, os.path.basename(file_path),
                    metadata['file_size_bytes'], metadata['coordinate_system'],
                    metadata['pixel_width'], metadata['pixel_height'],
                    metadata['raster_width'], metadata['raster_height'],
                    metadata['extent_wkt'], True
                ))
                
            self.conn.commit()
            return True
            
        except Exception as e:
            print(f"❌ Error inserting raster record: {e}")
            self.conn.rollback()
            return False
    
    def scan_raster_directory(self, raster_dir: str) -> List[Dict]:
        """Scan directory for raster files and extract metadata"""
        raster_files = []
        supported_extensions = ['.tif', '.tiff', '.img', '.nc', '.hdf']
        
        print(f"🔍 Scanning directory: {raster_dir}")
        
        for root, dirs, files in os.walk(raster_dir):
            for file in files:
                if any(file.lower().endswith(ext) for ext in supported_extensions):
                    file_path = os.path.join(root, file)
                    
                    # Extract NTS sheet and dataset type
                    nts_sheet = self.extract_nts_from_filename(file)
                    dataset_type = self.extract_dataset_type_from_filename(file)
                    
                    if nts_sheet and dataset_type:
                        raster_files.append({
                            'file_path': file_path,
                            'filename': file,
                            'nts_sheet': nts_sheet,
                            'dataset_type': dataset_type
                        })
                        print(f"  📄 Found: {file} -> NTS: {nts_sheet}, Type: {dataset_type}")
                    else:
                        print(f"  ⚠️ Skipped: {file} (could not extract NTS or dataset type)")
        
        print(f"✅ Found {len(raster_files)} raster files")
        return raster_files
    
    def populate_catalog(self, raster_dir: str):
        """Main function to populate raster catalog"""
        print("🚀 Starting raster catalog population...")
        
        # Scan directory for raster files
        raster_files = self.scan_raster_directory(raster_dir)
        
        if not raster_files:
            print("❌ No raster files found")
            return
        
        # Process each raster file
        success_count = 0
        error_count = 0
        
        for raster_info in raster_files:
            print(f"\n📊 Processing: {raster_info['filename']}")
            
            # Get dataset type ID
            dataset_type_id = self.get_dataset_type_id(raster_info['dataset_type'])
            if not dataset_type_id:
                print(f"  ❌ Dataset type '{raster_info['dataset_type']}' not found in database")
                error_count += 1
                continue
            
            # Extract raster metadata
            metadata = self.get_raster_metadata(raster_info['file_path'])
            if not metadata:
                print(f"  ❌ Could not read raster metadata")
                error_count += 1
                continue
            
            # Insert into catalog
            if self.insert_raster_record(
                raster_info['nts_sheet'], 
                dataset_type_id, 
                raster_info['file_path'], 
                metadata
            ):
                print(f"  ✅ Successfully cataloged")
                success_count += 1
            else:
                print(f"  ❌ Failed to insert into catalog")
                error_count += 1
        
        print(f"\n🎯 Catalog population complete:")
        print(f"  ✅ Success: {success_count}")
        print(f"  ❌ Errors: {error_count}")
    
    def close(self):
        """Close database connection"""
        if self.conn:
            self.conn.close()

def main():
    parser = argparse.ArgumentParser(description='Populate raster catalog for pipeline analysis')
    parser.add_argument('--raster-dir', required=True, help='Directory containing raster files')
    parser.add_argument('--db-config', required=True, help='JSON file with database configuration')
    
    args = parser.parse_args()
    
    # Load database configuration
    with open(args.db_config, 'r') as f:
        db_config = json.load(f)
    
    # Initialize and run populator
    populator = RasterCatalogPopulator(db_config)
    
    try:
        populator.connect_db()
        populator.populate_catalog(args.raster_dir)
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
# python populate_raster_catalog.py --raster-dir /data/rasters --db-config db_config.json
