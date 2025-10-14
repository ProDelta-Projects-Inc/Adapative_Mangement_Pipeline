#!/usr/bin/env python3
"""
Setup database schema and functions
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

def execute_sql_file(filename):
    """Execute SQL file"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        conn.autocommit = True
        
        with open(filename, 'r', encoding='utf-8') as f:
            sql_content = f.read()
        
        with conn.cursor() as cur:
            cur.execute(sql_content)
        
        print(f"✅ Successfully executed {filename}")
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Error executing {filename}: {e}")
        return False

def main():
    print("Setting up database schema and functions...")
    
    # Execute schema file
    if execute_sql_file('pipeline_analysis_schema_extended.sql'):
        print("✅ Schema setup complete")
    else:
        print("❌ Schema setup failed")
        return
    
    # Execute functions file
    if execute_sql_file('sample_area_generation_functions.sql'):
        print("✅ Functions setup complete")
    else:
        print("❌ Functions setup failed")
        return
    
    print("🎉 Database setup complete!")

if __name__ == '__main__':
    main()
