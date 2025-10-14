#!/usr/bin/env python3
"""
Quick API and Database Connection Test
Run this to verify your setup is working
"""

import requests
import psycopg2
import json

def test_database_connection():
    """Test direct database connection"""
    print("🗄️ Testing database connection...")
    try:
        conn = psycopg2.connect(
            host='localhost',
            database='genesis_llm_1_0',
            user='postgres',
            password=''
        )
        
        with conn.cursor() as cur:
            # Test basic connection
            cur.execute("SELECT version();")
            version = cur.fetchone()
            print(f"✅ Database connected: {version[0][:50]}...")
            
            # Check if tables exist
            cur.execute("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'public' 
                AND table_name LIKE 'pipeline_%'
                ORDER BY table_name;
            """)
            tables = cur.fetchall()
            print(f"📋 Pipeline tables found: {len(tables)}")
            for table in tables:
                print(f"   - {table[0]}")
            
            # Check projects
            cur.execute("SELECT COUNT(*) FROM pipeline_projects;")
            project_count = cur.fetchone()[0]
            print(f"📊 Projects in database: {project_count}")
            
            # Check routes
            cur.execute("SELECT COUNT(*) FROM pipeline_routes;")
            route_count = cur.fetchone()[0]
            print(f"🛤️ Routes in database: {route_count}")
            
            # Check KP points
            try:
                cur.execute("SELECT COUNT(*) FROM pipeline_kp_points;")
                kp_count = cur.fetchone()[0]
                print(f"📍 KP points in database: {kp_count}")
            except:
                print("⚠️ pipeline_kp_points table not found or empty")
        
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Database connection failed: {e}")
        return False

def test_api_endpoints():
    """Test API endpoints"""
    print("\n🔌 Testing API endpoints...")
    
    base_url = "http://localhost:5001/api"
    
    endpoints = [
        "/health",
        "/projects",
    ]
    
    for endpoint in endpoints:
        try:
            url = base_url + endpoint
            print(f"Testing: {url}")
            response = requests.get(url, timeout=5)
            
            if response.status_code == 200:
                data = response.json()
                print(f"✅ {endpoint}: OK")
                if endpoint == "/projects":
                    print(f"   Projects found: {len(data) if isinstance(data, list) else 'N/A'}")
            else:
                print(f"❌ {endpoint}: HTTP {response.status_code}")
                print(f"   Response: {response.text[:100]}...")
                
        except requests.exceptions.ConnectionError:
            print(f"❌ {endpoint}: Connection refused - API server not running")
        except Exception as e:
            print(f"❌ {endpoint}: {e}")

def main():
    print("🧪 Pipeline API & Database Connection Test")
    print("=" * 50)
    
    # Test database first
    db_ok = test_database_connection()
    
    # Test API endpoints
    test_api_endpoints()
    
    print("\n" + "=" * 50)
    if db_ok:
        print("✅ Database connection successful")
        print("🚀 Next steps:")
        print("   1. Start API server: python pipeline_project_api.py")
        print("   2. Test dashboard: http://localhost:5001/")
        print("   3. Check API health: http://localhost:5001/api/health")
    else:
        print("❌ Database connection failed")
        print("🔧 Troubleshooting:")
        print("   1. Ensure PostgreSQL is running")
        print("   2. Check database name: genesis_llm_1_0")
        print("   3. Verify user permissions")
        print("   4. Run database setup scripts if needed")

if __name__ == "__main__":
    main()
