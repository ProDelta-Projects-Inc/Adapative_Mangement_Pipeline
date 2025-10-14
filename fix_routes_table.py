#!/usr/bin/env python3
"""
Fix routes table to add missing columns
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

def fix_routes_table():
    """Add missing columns to routes table"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        conn.autocommit = True
        
        missing_columns = [
            "ALTER TABLE pipeline_routes ADD COLUMN IF NOT EXISTS geom_albers GEOMETRY(LineString, 3005);",
            "ALTER TABLE pipeline_routes ADD COLUMN IF NOT EXISTS total_kp_points INTEGER DEFAULT 0;",
            "ALTER TABLE pipeline_routes ADD COLUMN IF NOT EXISTS analysis_ready BOOLEAN DEFAULT FALSE;",
            "ALTER TABLE pipeline_routes ADD COLUMN IF NOT EXISTS length_km NUMERIC(10,3);"
        ]
        
        with conn.cursor() as cur:
            for sql in missing_columns:
                cur.execute(sql)
                print(f"✅ Executed: {sql}")
            
            # Update existing routes to have BC Albers geometry
            cur.execute("""
                UPDATE pipeline_routes 
                SET geom_albers = ST_Transform(geom, 3005),
                    length_km = ST_Length(geom::geography) / 1000.0
                WHERE geom_albers IS NULL AND geom IS NOT NULL;
            """)
            print("✅ Updated existing routes with BC Albers geometry")
        
        conn.close()
        print("✅ Routes table fixes complete!")
        
    except Exception as e:
        print(f"❌ Error: {e}")

def check_project_data():
    """Check if project 4 has the required data"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        
        with conn.cursor() as cur:
            # Check project 4
            cur.execute("SELECT * FROM pipeline_projects WHERE id = 4")
            project = cur.fetchone()
            if project:
                print(f"✅ Project 4 exists: {project[1]}")  # project_name is usually column 1
            else:
                print("❌ Project 4 not found")
                return
            
            # Check routes for project 4
            cur.execute("SELECT id, route_name, ST_Length(geom::geography) as length FROM pipeline_routes WHERE project_id = 4")
            routes = cur.fetchall()
            print(f"✅ Found {len(routes)} routes for project 4:")
            for route in routes:
                print(f"   - Route {route[0]}: {route[1]} ({route[2]:.1f}m)")
        
        conn.close()
        
    except Exception as e:
        print(f"❌ Error checking project data: {e}")

if __name__ == '__main__':
    print("Fixing routes table...")
    fix_routes_table()
    print("\nChecking project data...")
    check_project_data()
