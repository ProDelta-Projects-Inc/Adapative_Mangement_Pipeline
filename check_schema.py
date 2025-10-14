#!/usr/bin/env python3
"""
Check database schema completeness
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

def check_project_columns():
    """Check pipeline_projects table columns"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        
        with conn.cursor() as cur:
            cur.execute("""
                SELECT column_name, data_type, is_nullable
                FROM information_schema.columns 
                WHERE table_name = 'pipeline_projects'
                ORDER BY ordinal_position
            """)
            
            columns = cur.fetchall()
            print("=== PIPELINE_PROJECTS TABLE COLUMNS ===")
            for col_name, data_type, nullable in columns:
                print(f"  {col_name}: {data_type} {'(nullable)' if nullable == 'YES' else '(not null)'}")
        
        conn.close()
        
    except Exception as e:
        print(f"❌ Error checking columns: {e}")

def add_missing_columns():
    """Add missing columns if needed"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        conn.autocommit = True
        
        missing_columns = [
            "ALTER TABLE pipeline_projects ADD COLUMN IF NOT EXISTS row_width_meters NUMERIC(6,2) DEFAULT 30.0;",
            "ALTER TABLE pipeline_projects ADD COLUMN IF NOT EXISTS flow_direction VARCHAR(20) DEFAULT 'north_to_south';",
            "ALTER TABLE pipeline_projects ADD COLUMN IF NOT EXISTS kp_start_location VARCHAR(20) DEFAULT 'north';"
        ]
        
        with conn.cursor() as cur:
            for sql in missing_columns:
                cur.execute(sql)
                print(f"✅ Executed: {sql}")
        
        conn.close()
        print("✅ Missing columns added successfully")
        
    except Exception as e:
        print(f"❌ Error adding columns: {e}")

if __name__ == '__main__':
    print("Checking database schema...")
    check_project_columns()
    print("\nAdding missing columns...")
    add_missing_columns()
    print("\nRechecking columns...")
    check_project_columns()
