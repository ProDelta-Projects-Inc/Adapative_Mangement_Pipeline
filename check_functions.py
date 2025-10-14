#!/usr/bin/env python3
"""
Check if required functions exist in database
"""
import psycopg2
from dotenv import load_dotenv
import os

# Load environment variables
load_dotenv()

# Database configuration
DB_CONFIG = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'database': os.getenv('DB_NAME', 'genesis_llm_1_0'),
    'user': os.getenv('DB_USER', 'postgres'),
    'password': os.getenv('DB_PASSWORD', '')
}

def check_functions():
    """Check if required functions exist"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        
        required_functions = [
            'generate_complete_sample_areas',
            'get_sample_area_status',
            'generate_kp_points',
            'create_row_buffer',
            'generate_voronoi_polygons',
            'clip_voronoi_to_row'
        ]
        
        with conn.cursor() as cur:
            for func_name in required_functions:
                cur.execute("""
                    SELECT EXISTS (
                        SELECT 1 FROM pg_proc 
                        WHERE proname = %s
                    )
                """, (func_name,))
                
                exists = cur.fetchone()[0]
                status = "✅" if exists else "❌"
                print(f"{status} Function {func_name}: {'EXISTS' if exists else 'MISSING'}")
        
        conn.close()
        
    except Exception as e:
        print(f"❌ Error checking functions: {e}")

def check_tables():
    """Check if required tables exist"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        
        required_tables = [
            'pipeline_projects',
            'pipeline_routes', 
            'pipeline_kp_points',
            'pipeline_sample_areas',
            'pipeline_analysis_progress'
        ]
        
        with conn.cursor() as cur:
            for table_name in required_tables:
                cur.execute("""
                    SELECT EXISTS (
                        SELECT 1 FROM information_schema.tables 
                        WHERE table_name = %s
                    )
                """, (table_name,))
                
                exists = cur.fetchone()[0]
                status = "✅" if exists else "❌"
                print(f"{status} Table {table_name}: {'EXISTS' if exists else 'MISSING'}")
        
        conn.close()
        
    except Exception as e:
        print(f"❌ Error checking tables: {e}")

if __name__ == '__main__':
    print("Checking database setup...")
    print("\n=== TABLES ===")
    check_tables()
    print("\n=== FUNCTIONS ===")
    check_functions()
