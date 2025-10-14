#!/usr/bin/env python3
"""
Install PostGIS functions for sample area generation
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

def install_functions():
    """Install the sample area generation functions"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        conn.autocommit = True
        
        print("Installing PostGIS functions...")
        
        # Read and execute the functions file
        with open('sample_area_generation_functions.sql', 'r', encoding='utf-8') as f:
            sql_content = f.read()
        
        with conn.cursor() as cur:
            # Split by function definitions and execute each one
            functions = sql_content.split('CREATE OR REPLACE FUNCTION')
            
            for i, func in enumerate(functions):
                if i == 0:  # Skip the first part (comments)
                    continue
                
                func_sql = 'CREATE OR REPLACE FUNCTION' + func
                
                try:
                    cur.execute(func_sql)
                    print(f"✅ Installed function {i}")
                except Exception as e:
                    print(f"❌ Error installing function {i}: {e}")
        
        conn.close()
        print("✅ Functions installation complete!")
        
    except Exception as e:
        print(f"❌ Error: {e}")

def test_function():
    """Test if the main function exists"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        
        with conn.cursor() as cur:
            cur.execute("""
                SELECT EXISTS (
                    SELECT 1 FROM pg_proc 
                    WHERE proname = 'generate_complete_sample_areas'
                )
            """)
            
            exists = cur.fetchone()[0]
            if exists:
                print("✅ generate_complete_sample_areas function exists")
            else:
                print("❌ generate_complete_sample_areas function missing")
        
        conn.close()
        
    except Exception as e:
        print(f"❌ Error testing function: {e}")

if __name__ == '__main__':
    print("Installing sample area generation functions...")
    install_functions()
    print("\nTesting function installation...")
    test_function()
