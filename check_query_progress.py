#!/usr/bin/env python3
"""
Check PostgreSQL query progress and status
"""
import psycopg2
import os
from datetime import datetime, timedelta
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def get_db_connection():
    """Get database connection"""
    return psycopg2.connect(
        host=os.getenv('DB_HOST', 'localhost'),
        port=os.getenv('DB_PORT', '5432'),
        database=os.getenv('DB_NAME', 'pipeline_analysis'),
        user=os.getenv('DB_USER', 'postgres'),
        password=os.getenv('DB_PASSWORD', 'your_password')
    )

def check_active_queries():
    """Check all active queries and their runtime"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    query = """
    SELECT 
        pid,
        now() - pg_stat_activity.query_start AS duration,
        query_start,
        state,
        query,
        application_name,
        client_addr,
        wait_event_type,
        wait_event
    FROM pg_stat_activity 
    WHERE state = 'active' 
        AND query NOT LIKE '%pg_stat_activity%'
        AND query_start IS NOT NULL
    ORDER BY query_start;
    """
    
    cursor.execute(query)
    results = cursor.fetchall()
    
    print("=" * 80)
    print("🔍 ACTIVE POSTGRESQL QUERIES")
    print("=" * 80)
    
    if not results:
        print("❌ No active queries found")
        return
    
    for row in results:
        pid, duration, query_start, state, query, app_name, client_addr, wait_event_type, wait_event = row
        
        print(f"\n📊 Process ID: {pid}")
        print(f"⏱️  Duration: {duration}")
        print(f"🕐 Started: {query_start}")
        print(f"📍 State: {state}")
        print(f"🔧 App: {app_name or 'Unknown'}")
        
        if wait_event_type:
            print(f"⏳ Waiting on: {wait_event_type} - {wait_event}")
        else:
            print("✅ Currently executing (not waiting)")
        
        # Show first 200 chars of query
        query_preview = query[:200] + "..." if len(query) > 200 else query
        print(f"📝 Query: {query_preview}")
        print("-" * 60)
    
    cursor.close()
    conn.close()

def check_locks_and_blocking():
    """Check for locks and blocking queries"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    query = """
    SELECT 
        blocked_locks.pid AS blocked_pid,
        blocked_activity.usename AS blocked_user,
        blocking_locks.pid AS blocking_pid,
        blocking_activity.usename AS blocking_user,
        blocked_activity.query AS blocked_statement,
        blocking_activity.query AS current_statement_in_blocking_process,
        blocked_activity.application_name AS blocked_application,
        blocking_activity.application_name AS blocking_application
    FROM pg_catalog.pg_locks blocked_locks
    JOIN pg_catalog.pg_stat_activity blocked_activity ON blocked_activity.pid = blocked_locks.pid
    JOIN pg_catalog.pg_locks blocking_locks 
        ON blocking_locks.locktype = blocked_locks.locktype
        AND blocking_locks.DATABASE IS NOT DISTINCT FROM blocked_locks.DATABASE
        AND blocking_locks.relation IS NOT DISTINCT FROM blocked_locks.relation
        AND blocking_locks.page IS NOT DISTINCT FROM blocked_locks.page
        AND blocking_locks.tuple IS NOT DISTINCT FROM blocked_locks.tuple
        AND blocking_locks.virtualxid IS NOT DISTINCT FROM blocked_locks.virtualxid
        AND blocking_locks.transactionid IS NOT DISTINCT FROM blocked_locks.transactionid
        AND blocking_locks.classid IS NOT DISTINCT FROM blocked_locks.classid
        AND blocking_locks.objid IS NOT DISTINCT FROM blocked_locks.objid
        AND blocking_locks.objsubid IS NOT DISTINCT FROM blocked_locks.objsubid
        AND blocking_locks.pid != blocked_locks.pid
    JOIN pg_catalog.pg_stat_activity blocking_activity ON blocking_activity.pid = blocking_locks.pid
    WHERE NOT blocked_locks.GRANTED;
    """
    
    cursor.execute(query)
    results = cursor.fetchall()
    
    print("\n" + "=" * 80)
    print("🔒 BLOCKING QUERIES CHECK")
    print("=" * 80)
    
    if not results:
        print("✅ No blocking queries found - your query is running freely!")
    else:
        print("⚠️  Found blocking queries:")
        for row in results:
            blocked_pid, blocked_user, blocking_pid, blocking_user, blocked_query, blocking_query, blocked_app, blocking_app = row
            print(f"\n🚫 Blocked PID: {blocked_pid} (User: {blocked_user})")
            print(f"🛑 Blocking PID: {blocking_pid} (User: {blocking_user})")
            print(f"📝 Blocked Query: {blocked_query[:100]}...")
            print(f"📝 Blocking Query: {blocking_query[:100]}...")
    
    cursor.close()
    conn.close()

def check_database_activity():
    """Check overall database activity and connections"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Check connection count
    cursor.execute("""
        SELECT count(*) as total_connections,
               count(*) FILTER (WHERE state = 'active') as active_connections,
               count(*) FILTER (WHERE state = 'idle') as idle_connections
        FROM pg_stat_activity;
    """)
    
    total_conn, active_conn, idle_conn = cursor.fetchone()
    
    print("\n" + "=" * 80)
    print("📊 DATABASE ACTIVITY SUMMARY")
    print("=" * 80)
    print(f"🔗 Total Connections: {total_conn}")
    print(f"⚡ Active Connections: {active_conn}")
    print(f"💤 Idle Connections: {idle_conn}")
    
    # Check for long-running transactions
    cursor.execute("""
        SELECT pid, now() - xact_start as duration, query
        FROM pg_stat_activity 
        WHERE xact_start IS NOT NULL 
        AND now() - xact_start > interval '5 minutes'
        ORDER BY duration DESC;
    """)
    
    long_transactions = cursor.fetchall()
    
    if long_transactions:
        print(f"\n⏰ Long-running transactions (>5 min): {len(long_transactions)}")
        for pid, duration, query in long_transactions[:3]:  # Show top 3
            print(f"   PID {pid}: {duration} - {query[:50]}...")
    else:
        print("\n✅ No long-running transactions detected")
    
    cursor.close()
    conn.close()

def main():
    """Main function to run all checks"""
    try:
        print(f"🕐 Query Status Check - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        check_active_queries()
        check_locks_and_blocking()
        check_database_activity()
        
        print("\n" + "=" * 80)
        print("💡 RECOMMENDATIONS:")
        print("=" * 80)
        print("• If your query is still active and not blocked, it's working!")
        print("• Large province files can take 30-60+ minutes")
        print("• Check PostgreSQL logs for more detailed progress")
        print("• Consider adding LIMIT for testing on smaller datasets")
        print("• Monitor system resources (CPU, Memory, Disk I/O)")
        
    except Exception as e:
        print(f"❌ Error checking query status: {e}")
        print("Make sure your database connection settings are correct in .env file")

if __name__ == "__main__":
    main()
