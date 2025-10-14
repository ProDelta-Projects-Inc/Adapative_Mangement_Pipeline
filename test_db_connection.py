#!/usr/bin/env python3
"""
Quick database connection test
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

print("Testing database connection...")
print(f"Host: {DB_CONFIG['host']}")
print(f"Database: {DB_CONFIG['database']}")
print(f"User: {DB_CONFIG['user']}")
print(f"Password: {'*' * len(DB_CONFIG['password']) if DB_CONFIG['password'] else '(empty)'}")

try:
    # Test connection
    conn = psycopg2.connect(**DB_CONFIG)
    print("✅ Database connection successful!")
    
    # Test if projects table exists
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM pipeline_projects;")
        count = cur.fetchone()[0]
        print(f"✅ Found {count} projects in database")
        
        if count > 0:
            cur.execute("SELECT id, project_name, development_year FROM pipeline_projects LIMIT 5;")
            projects = cur.fetchall()
            print("📋 Existing projects:")
            for project in projects:
                print(f"   - ID: {project[0]}, Name: {project[1]}, Year: {project[2]}")
    
    conn.close()
    
except psycopg2.OperationalError as e:
    print(f"❌ Database connection failed: {e}")
    print("\n🔧 Troubleshooting:")
    print("1. Check if PostgreSQL is running")
    print("2. Verify database name, username, and password in .env file")
    print("3. Make sure the database 'genesis_llm_1_0' exists")
    
except Exception as e:
    print(f"❌ Error: {e}")
