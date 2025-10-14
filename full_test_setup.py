#!/usr/bin/env python3
"""
Full test setup - prepare everything for a complete real-time test
"""
import psycopg2
from dotenv import load_dotenv
import os
import requests

# Load environment variables
load_dotenv()

# Database configuration
DB_CONFIG = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'database': os.getenv('DB_NAME', 'genesis_llm_1_0'),
    'user': os.getenv('DB_USER', 'postgres'),
    'password': os.getenv('DB_PASSWORD', '')
}

API_BASE = 'http://localhost:5001/api'

def clear_all_analysis_data():
    """Clear all analysis data for a fresh test"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        conn.autocommit = True
        
        with conn.cursor() as cur:
            print("🧹 Clearing all analysis data for fresh test...")
            
            # Clear all analysis data for route 4
            cur.execute("DELETE FROM pipeline_analysis_progress WHERE route_id = 4")
            cur.execute("DELETE FROM pipeline_vector_analysis WHERE route_id = 4") 
            cur.execute("DELETE FROM pipeline_sample_areas WHERE route_id = 4")
            cur.execute("DELETE FROM pipeline_kp_points WHERE route_id = 4")
            
            # Reset route status
            cur.execute("UPDATE pipeline_routes SET analysis_ready = FALSE, total_kp_points = 0 WHERE id = 4")
            
            print("✅ All analysis data cleared!")
        
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Error clearing data: {e}")
        return False

def check_api_health():
    """Check if API server is running"""
    try:
        response = requests.get(f'{API_BASE}/health', timeout=5)
        if response.status_code == 200:
            print("✅ API server is running on port 5001")
            return True
        else:
            print(f"❌ API health check failed: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Cannot connect to API server: {e}")
        return False

def check_database_functions():
    """Verify all required functions exist"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        
        required_functions = [
            'generate_kp_points',
            'calculate_vector_analysis', 
            'run_comprehensive_analysis',
            'create_row_buffer',
            'generate_voronoi_polygons',
            'clip_voronoi_to_row'
        ]
        
        with conn.cursor() as cur:
            print("🔍 Checking database functions...")
            all_exist = True
            
            for func_name in required_functions:
                cur.execute("""
                    SELECT EXISTS (
                        SELECT 1 FROM pg_proc 
                        WHERE proname = %s
                    )
                """, (func_name,))
                
                exists = cur.fetchone()[0]
                status = "✅" if exists else "❌"
                print(f"   {status} {func_name}")
                
                if not exists:
                    all_exist = False
        
        conn.close()
        return all_exist
        
    except Exception as e:
        print(f"❌ Error checking functions: {e}")
        return False

def check_project_data():
    """Verify project 4 exists and has route data"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        
        with conn.cursor() as cur:
            # Check project 4
            cur.execute("SELECT project_name FROM pipeline_projects WHERE id = 4")
            project = cur.fetchone()
            
            if project:
                print(f"✅ Project 4 exists: {project[0]}")
            else:
                print("❌ Project 4 not found")
                return False
            
            # Check route 4
            cur.execute("SELECT route_name, ST_Length(geom::geography) as length FROM pipeline_routes WHERE id = 4")
            route = cur.fetchone()
            
            if route:
                print(f"✅ Route 4 exists: {route[0]} ({route[1]/1000:.1f} km)")
            else:
                print("❌ Route 4 not found")
                return False
        
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Error checking project data: {e}")
        return False

def show_test_instructions():
    """Show instructions for the full test"""
    print("\n" + "🎬 FULL TEST INSTRUCTIONS" + "\n" + "=" * 60)
    print("1. 🌐 Open your browser and go to the Pipeline Analysis page")
    print("2. 🔄 Refresh the page (F5) to ensure latest code is loaded")
    print("3. 📋 Select 'Fort Mac Test (2024)' from the project dropdown")
    print("4. 🚀 Click the 'Run Analysis' button")
    print("5. 👀 Watch the progress modal:")
    print("   • Modal opens immediately")
    print("   • Progress bars fill gradually during processing")
    print("   • Real-time status updates every 500ms")
    print("   • Sample Area Generation: ~60-90 seconds")
    print("   • Vector Analysis: ~30-60 seconds")
    print("   • Results summary displays for 12 seconds")
    print("   • Modal auto-closes")
    print("\n📊 Expected Timeline:")
    print("   • Total processing: ~2-3 minutes")
    print("   • Modal display: ~3-4 minutes total")
    print("   • 2,642 KP points will be generated")
    print("   • 2,642 sample areas will be created")
    print("   • Vector analysis with azimuth/deflection")
    print("\n🎯 What to Watch For:")
    print("   • Progress bars filling incrementally (not instantly)")
    print("   • Status changing from Pending → Processing → Completed")
    print("   • Current step descriptions updating in real-time")
    print("   • Modal staying open until truly complete")
    print("   • Beautiful results summary at the end")

def main():
    print("🚀 FULL REAL-TIME PROGRESS TEST SETUP")
    print("=" * 60)
    
    # Step 1: Check API
    print("\n1. Checking API server...")
    if not check_api_health():
        print("❌ API server not running. Please start it first:")
        print("   python pipeline_project_api.py")
        return
    
    # Step 2: Check database functions
    print("\n2. Checking database functions...")
    if not check_database_functions():
        print("❌ Some functions missing. Please run setup scripts.")
        return
    
    # Step 3: Check project data
    print("\n3. Checking project data...")
    if not check_project_data():
        print("❌ Project/route data missing.")
        return
    
    # Step 4: Clear existing data
    print("\n4. Clearing existing analysis data...")
    if not clear_all_analysis_data():
        print("❌ Failed to clear data.")
        return
    
    # Step 5: Show test instructions
    print("\n✅ SETUP COMPLETE!")
    show_test_instructions()
    
    print(f"\n🎉 Ready for full test!")
    print(f"   Everything is set up for real-time progress tracking.")
    print(f"   The analysis will take ~2-3 minutes with visible progress.")

if __name__ == '__main__':
    main()
