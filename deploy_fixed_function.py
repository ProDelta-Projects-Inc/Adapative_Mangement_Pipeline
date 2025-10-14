#!/usr/bin/env python3
"""
Deploy the fixed raster sampling function
"""

import psycopg2
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def get_db_connection():
    """Get database connection"""
    try:
        conn = psycopg2.connect(
            host=os.getenv('DB_HOST', 'localhost'),
            database=os.getenv('DB_NAME', 'pipeline_projects'),
            user=os.getenv('DB_USER', 'postgres'),
            password=os.getenv('DB_PASSWORD', 'your_password_here')
        )
        return conn
    except Exception as e:
        print(f"❌ Database connection failed: {e}")
        return None

def deploy_function():
    """Deploy the fixed function"""
    conn = get_db_connection()
    if not conn:
        return False
    
    try:
        # Read the SQL file
        with open('fixed_raster_sampling.sql', 'r', encoding='utf-8') as f:
            sql_content = f.read()
        
        cursor = conn.cursor()
        cursor.execute(sql_content)
        conn.commit()
        
        print("✅ Fixed raster sampling function deployed successfully")
        
        cursor.close()
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Error deploying function: {e}")
        return False

def test_single_point():
    """Test sampling a single point"""
    conn = get_db_connection()
    if not conn:
        return
    
    try:
        cursor = conn.cursor()
        
        print("\n🧪 Testing single point sampling...")
        cursor.execute("SELECT * FROM test_single_point_sampling(4);")
        
        result = cursor.fetchone()
        if result:
            kp_value, longitude, latitude, nts_tile, elevation_sampled, file_path, coord_system = result
            print(f"   KP Value: {kp_value}")
            print(f"   Coordinates: ({longitude:.6f}, {latitude:.6f})")
            print(f"   NTS Tile: {nts_tile}")
            print(f"   Elevation Sampled: {elevation_sampled}")
            print(f"   File Path: {file_path}")
            print(f"   Coordinate System: {coord_system}")
            
            if elevation_sampled is not None:
                print("✅ Single point sampling SUCCESSFUL!")
            else:
                print("⚠️  Single point sampling returned NULL")
        else:
            print("❌ No test result returned")
        
        cursor.close()
        conn.close()
        
    except Exception as e:
        print(f"❌ Error testing single point: {e}")

def run_full_analysis():
    """Run the full analysis"""
    conn = get_db_connection()
    if not conn:
        return
    
    try:
        cursor = conn.cursor()
        
        print("\n🚀 Running full raster analysis...")
        cursor.execute("SELECT * FROM genesis_terrain_sampling_analysis(4, 10.0);")
        
        result = cursor.fetchone()
        if result:
            success, points_created, nts_tiles, elev_samples, slope_samples, aspect_samples, time_seconds, message = result
            print(f"   Success: {success}")
            print(f"   Points Processed: {points_created}")
            print(f"   NTS Tiles Used: {nts_tiles}")
            print(f"   Elevation Samples: {elev_samples}")
            print(f"   Slope Samples: {slope_samples}")
            print(f"   Aspect Samples: {aspect_samples}")
            print(f"   Processing Time: {time_seconds:.2f} seconds")
            print(f"   Message: {message}")
            
            if elev_samples > 0:
                print("✅ Full analysis SUCCESSFUL!")
            else:
                print("⚠️  Full analysis completed but no samples obtained")
        
        cursor.close()
        conn.close()
        
    except Exception as e:
        print(f"❌ Error running full analysis: {e}")

def main():
    """Main function"""
    print("🔧 DEPLOYING FIXED RASTER SAMPLING FUNCTION")
    print("=" * 50)
    
    # 1. Deploy function
    if deploy_function():
        # 2. Test single point
        test_single_point()
        
        # 3. Ask user if they want to run full analysis
        response = input("\n❓ Run full analysis? (y/n): ").lower().strip()
        if response in ['y', 'yes']:
            run_full_analysis()
        else:
            print("ℹ️  Skipping full analysis. You can run it manually with:")
            print("   SELECT * FROM genesis_terrain_sampling_analysis(4, 10.0);")

if __name__ == "__main__":
    main()
