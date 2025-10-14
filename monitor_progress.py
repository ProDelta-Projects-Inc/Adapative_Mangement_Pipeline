#!/usr/bin/env python3
"""
Monitor progress in real-time from database
Run this in a separate terminal while testing
"""
import psycopg2
from dotenv import load_dotenv
import os
import time
import sys

# Load environment variables
load_dotenv()

# Database configuration
DB_CONFIG = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'database': os.getenv('DB_NAME', 'genesis_llm_1_0'),
    'user': os.getenv('DB_USER', 'postgres'),
    'password': os.getenv('DB_PASSWORD', '')
}

def monitor_database_progress():
    """Monitor progress directly from database"""
    print("📊 Real-Time Database Progress Monitor")
    print("=" * 50)
    print("Monitoring route 4 analysis progress...")
    print("Press Ctrl+C to stop\n")
    
    start_time = time.time()
    last_progress = {}
    
    try:
        while True:
            try:
                conn = psycopg2.connect(**DB_CONFIG)
                
                with conn.cursor() as cur:
                    # Get current progress
                    cur.execute("""
                        SELECT 
                            analysis_type,
                            status,
                            progress_percent,
                            current_step,
                            started_at,
                            completed_at
                        FROM pipeline_analysis_progress 
                        WHERE route_id = 4 
                        ORDER BY analysis_type, created_at DESC
                    """)
                    
                    progress_records = cur.fetchall()
                    
                    # Get counts
                    cur.execute("SELECT COUNT(*) FROM pipeline_kp_points WHERE route_id = 4")
                    kp_count = cur.fetchone()[0]
                    
                    cur.execute("SELECT COUNT(*) FROM pipeline_sample_areas WHERE route_id = 4")
                    area_count = cur.fetchone()[0]
                    
                    cur.execute("SELECT COUNT(*) FROM pipeline_vector_analysis WHERE route_id = 4")
                    vector_count = cur.fetchone()[0]
                
                conn.close()
                
                # Clear screen and show current status
                os.system('cls' if os.name == 'nt' else 'clear')
                
                elapsed = time.time() - start_time
                print("📊 Real-Time Database Progress Monitor")
                print("=" * 50)
                print(f"⏱️  Elapsed: {elapsed:.1f}s | KP Points: {kp_count} | Areas: {area_count} | Vector: {vector_count}")
                print("-" * 50)
                
                if progress_records:
                    # Group by analysis type
                    current_progress = {}
                    for record in progress_records:
                        analysis_type = record[0]
                        if analysis_type not in current_progress:
                            current_progress[analysis_type] = record
                    
                    for analysis_type, record in current_progress.items():
                        status = record[1]
                        percent = record[2] or 0
                        current_step = record[3] or "Starting..."
                        
                        # Status icon
                        if status == 'completed':
                            icon = "✅"
                        elif status == 'processing':
                            icon = "🔄"
                        else:
                            icon = "⏳"
                        
                        # Progress bar
                        bar_length = 30
                        filled = int(bar_length * percent / 100)
                        bar = "█" * filled + "░" * (bar_length - filled)
                        
                        print(f"{icon} {analysis_type.upper()}")
                        print(f"   [{bar}] {percent}%")
                        print(f"   {current_step}")
                        print()
                    
                    # Check if all complete
                    all_complete = all(record[1] == 'completed' for record in current_progress.values())
                    if all_complete and len(current_progress) >= 2:  # At least sample_areas and vector_analysis
                        print("🎉 ANALYSIS COMPLETE!")
                        print(f"   Total time: {elapsed:.1f} seconds")
                        print(f"   Final counts: {kp_count} KP points, {area_count} areas, {vector_count} vector points")
                        break
                        
                else:
                    print("⏳ Waiting for analysis to start...")
                    print("   Click 'Run Analysis' in the browser to begin")
                
                time.sleep(1)  # Update every second
                
            except KeyboardInterrupt:
                print("\n\n👋 Monitoring stopped by user")
                break
            except Exception as e:
                print(f"❌ Monitoring error: {e}")
                time.sleep(2)
                
    except KeyboardInterrupt:
        print("\n\n👋 Monitoring stopped")

if __name__ == '__main__':
    monitor_database_progress()
