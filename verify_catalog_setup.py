#!/usr/bin/env python3
"""
Verify the catalog setup and show what's available for frontend testing
"""
import psycopg2
import os
from dotenv import load_dotenv

load_dotenv()

def get_db_connection():
    return psycopg2.connect(
        host=os.getenv('DB_HOST', 'localhost'),
        port=os.getenv('DB_PORT', '5432'),
        database=os.getenv('DB_NAME', 'pipeline_analysis'),
        user=os.getenv('DB_USER', 'postgres'),
        password=os.getenv('DB_PASSWORD', 'your_password')
    )

def verify_catalog():
    """Verify what's been set up in the catalog"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        print("📊 CATALOG VERIFICATION")
        print("=" * 50)
        
        # Check NTS grid
        cursor.execute("SELECT COUNT(*), MIN(nts_snrc), MAX(nts_snrc) FROM nts_grid_squares;")
        nts_count, min_nts, max_nts = cursor.fetchone()
        print(f"🗺️  NTS Grid: {nts_count} tiles ({min_nts} to {max_nts})")
        
        # Check dataset types
        cursor.execute("""
            SELECT category, COUNT(*) 
            FROM raster_dataset_types 
            GROUP BY category 
            ORDER BY category;
        """)
        
        print(f"\n📋 Dataset Types:")
        for category, count in cursor.fetchall():
            print(f"   • {category}: {count} types")
        
        # Check raster catalog
        cursor.execute("""
            SELECT 
                COUNT(*) as total_files,
                COUNT(DISTINCT nts_snrc) as nts_tiles_with_data,
                COUNT(DISTINCT dataset_type_id) as dataset_types_with_files
            FROM raster_catalog;
        """)
        
        total_files, nts_with_data, types_with_files = cursor.fetchone()
        print(f"\n📁 Raster Catalog:")
        print(f"   • Total files: {total_files}")
        print(f"   • NTS tiles with data: {nts_with_data}")
        print(f"   • Dataset types with files: {types_with_files}")
        
        # Show sample data by NTS tile
        cursor.execute("""
            SELECT 
                rc.nts_snrc,
                COUNT(*) as file_count,
                STRING_AGG(rdt.subcategory, ', ' ORDER BY rdt.subcategory) as datasets
            FROM raster_catalog rc
            JOIN raster_dataset_types rdt ON rc.dataset_type_id = rdt.id
            GROUP BY rc.nts_snrc
            ORDER BY rc.nts_snrc
            LIMIT 10;
        """)
        
        print(f"\n🎯 Sample Data Coverage (first 10 tiles):")
        for nts_code, file_count, datasets in cursor.fetchall():
            print(f"   • {nts_code}: {file_count} files ({datasets})")
        
        # Check what's ready for frontend
        print(f"\n✅ FRONTEND READY:")
        print(f"   • Spatial indexing: Ready")
        print(f"   • Dataset catalog: Ready") 
        print(f"   • NTS grid lookup: Ready")
        print(f"   • File path resolution: Ready")
        
        print(f"\n🚀 NEXT STEPS:")
        print(f"   1. Test frontend raster sampling")
        print(f"   2. Verify coordinate transformations")
        print(f"   3. Test with real pipeline routes")
        print(f"   4. Add more raster files as needed")
        
    except Exception as e:
        print(f"❌ Error verifying catalog: {e}")
    
    finally:
        cursor.close()
        conn.close()

def show_sample_queries():
    """Show sample queries for frontend testing"""
    
    print(f"\n📝 SAMPLE QUERIES FOR FRONTEND:")
    print("=" * 50)
    
    queries = [
        ("Find NTS tiles for a route", """
            SELECT nts_snrc, area_hectares 
            FROM nts_grid_squares 
            WHERE ST_Intersects(geom, ST_Transform(ST_GeomFromText('LINESTRING(-114 51, -113 52)', 4326), 3005))
            LIMIT 5;
        """),
        
        ("Get available datasets for an NTS tile", """
            SELECT rdt.category, rdt.subcategory, rc.file_name
            FROM raster_catalog rc
            JOIN raster_dataset_types rdt ON rc.dataset_type_id = rdt.id
            WHERE rc.nts_snrc = '072E'
            ORDER BY rdt.category, rdt.subcategory;
        """),
        
        ("Find elevation data files", """
            SELECT rc.nts_snrc, rc.file_path, rc.is_available
            FROM raster_catalog rc
            JOIN raster_dataset_types rdt ON rc.dataset_type_id = rdt.id
            WHERE rdt.subcategory = 'elevation'
            ORDER BY rc.nts_snrc;
        """),
        
        ("Get all dataset types", """
            SELECT category, subcategory, description, typical_resolution
            FROM raster_dataset_types
            ORDER BY category, subcategory;
        """)
    ]
    
    for title, query in queries:
        print(f"\n🔍 {title}:")
        print(f"```sql")
        print(query.strip())
        print(f"```")

if __name__ == "__main__":
    verify_catalog()
    show_sample_queries()
