#!/usr/bin/env python3
"""
Simple progress checker for long-running queries
"""
import psycopg2
import os
import time
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

def get_db_connection():
    return psycopg2.connect(
        host=os.getenv('DB_HOST', 'localhost'),
        port=os.getenv('DB_PORT', '5432'),
        database=os.getenv('DB_NAME', 'pipeline_analysis'),
        user=os.getenv('DB_USER', 'postgres'),
        password=os.getenv('DB_PASSWORD', 'your_password')
    )

def check_main_query():
    """Check the main comprehensive analysis query"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Find the main query
    cursor.execute("""
        SELECT pid, now() - query_start AS duration, query_start, state
        FROM pg_stat_activity 
        WHERE query LIKE '%run_comprehensive_analysis%'
        AND state = 'active';
    """)
    
    result = cursor.fetchone()
    
    if result:
        pid, duration, start_time, state = result
        print(f"🟢 QUERY IS RUNNING!")
        print(f"   Process ID: {pid}")
        print(f"   Duration: {duration}")
        print(f"   Started: {start_time}")
        print(f"   Status: {state}")
        
        # Check if it's making progress (not stuck)
        cursor.execute("""
            SELECT count(*) FROM pg_stat_activity 
            WHERE pid = %s AND wait_event IS NULL;
        """, (pid,))
        
        not_waiting = cursor.fetchone()[0]
        if not_waiting:
            print("   ✅ Actively processing (not waiting)")
        else:
            print("   ⏳ Currently waiting on something")
            
    else:
        print("❌ Main query not found or completed")
    
    cursor.close()
    conn.close()
    return result is not None

def main():
    print(f"🕐 {datetime.now().strftime('%H:%M:%S')} - Quick Progress Check")
    print("=" * 50)
    
    if check_main_query():
        print("\n💡 Your query is working! Large datasets take time.")
        print("   Typical runtime: 30 minutes to several hours")
        print("   Province-wide analysis can take 6-12+ hours")
    else:
        print("\n❓ Query may have completed or encountered an issue")
        print("   Check your application or database logs")

if __name__ == "__main__":
    main()
