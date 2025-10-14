import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Database configuration
DB_HOST = os.getenv('DB_HOST', 'localhost')
DB_USER = os.getenv('DB_USER', 'postgres')
DB_PASSWORD = os.getenv('DB_PASSWORD', 'your_password_here')
DB_NAME = 'pipeline_projects'

def create_database():
    """Create the pipeline_projects database if it doesn't exist"""
    try:
        # Connect to PostgreSQL server (not to a specific database)
        conn = psycopg2.connect(
            host=DB_HOST,
            user=DB_USER,
            password=DB_PASSWORD,
            database='postgres'  # Connect to default postgres database
        )
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        
        with conn.cursor() as cur:
            # Check if database exists
            cur.execute("SELECT 1 FROM pg_catalog.pg_database WHERE datname = %s", (DB_NAME,))
            exists = cur.fetchone()
            
            if not exists:
                cur.execute(f'CREATE DATABASE "{DB_NAME}"')
                print(f"Database '{DB_NAME}' created successfully")
            else:
                print(f"Database '{DB_NAME}' already exists")
        
        conn.close()
        return True
    except Exception as e:
        print(f"Error creating database: {e}")
        return False

def setup_tables():
    """Create tables and setup PostGIS extension"""
    try:
        conn = psycopg2.connect(
            host=DB_HOST,
            user=DB_USER,
            password=DB_PASSWORD,
            database=DB_NAME
        )
        
        with conn.cursor() as cur:
            # Enable PostGIS extension
            cur.execute("CREATE EXTENSION IF NOT EXISTS postgis")
            print("PostGIS extension enabled")
            
            # Read and execute schema file
            schema_file = 'pipeline_project_schema.sql'
            if os.path.exists(schema_file):
                with open(schema_file, 'r') as f:
                    schema_sql = f.read()
                cur.execute(schema_sql)
                print("Database schema created successfully")
            else:
                # Create basic schema if file doesn't exist
                create_basic_schema(cur)
                print("Basic database schema created")
            
            conn.commit()
        
        conn.close()
        return True
    except Exception as e:
        print(f"Error setting up tables: {e}")
        return False

def create_basic_schema(cur):
    """Create basic schema if schema file doesn't exist"""
    schema_sql = """
    -- Pipeline Projects Table
    CREATE TABLE IF NOT EXISTS pipeline_projects (
        id SERIAL PRIMARY KEY,
        project_name VARCHAR(255) NOT NULL,
        year INTEGER,
        row_type VARCHAR(100),
        province VARCHAR(100),
        diameter DECIMAL(10,2),
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );

    -- Pipeline Routes Table
    CREATE TABLE IF NOT EXISTS pipeline_routes (
        id SERIAL PRIMARY KEY,
        project_id INTEGER REFERENCES pipeline_projects(id) ON DELETE CASCADE,
        route_name VARCHAR(255),
        geometry GEOMETRY(LINESTRING, 4326),
        length_m DECIMAL(15,2),
        original_filename VARCHAR(255),
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );

    -- Route Analysis Table (for future use)
    CREATE TABLE IF NOT EXISTS route_analysis (
        id SERIAL PRIMARY KEY,
        route_id INTEGER REFERENCES pipeline_routes(id) ON DELETE CASCADE,
        analysis_type VARCHAR(100),
        analysis_data JSONB,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );

    -- Create indexes for better performance
    CREATE INDEX IF NOT EXISTS idx_pipeline_routes_project_id ON pipeline_routes(project_id);
    CREATE INDEX IF NOT EXISTS idx_pipeline_routes_geometry ON pipeline_routes USING GIST(geometry);
    CREATE INDEX IF NOT EXISTS idx_route_analysis_route_id ON route_analysis(route_id);

    -- Trigger to automatically calculate route length
    CREATE OR REPLACE FUNCTION update_route_length()
    RETURNS TRIGGER AS $$
    BEGIN
        NEW.length_m = ST_Length(NEW.geometry::geography);
        RETURN NEW;
    END;
    $$ LANGUAGE plpgsql;

    CREATE TRIGGER trigger_update_route_length
        BEFORE INSERT OR UPDATE ON pipeline_routes
        FOR EACH ROW
        EXECUTE FUNCTION update_route_length();

    -- Function to export routes as GeoJSON
    CREATE OR REPLACE FUNCTION get_project_routes_geojson(project_id_param INTEGER)
    RETURNS JSON AS $$
    DECLARE
        result JSON;
    BEGIN
        SELECT json_build_object(
            'type', 'FeatureCollection',
            'features', json_agg(
                json_build_object(
                    'type', 'Feature',
                    'properties', json_build_object(
                        'id', r.id,
                        'route_name', r.route_name,
                        'length_m', r.length_m,
                        'length_km', ROUND((r.length_m / 1000)::numeric, 2),
                        'created_at', r.created_at
                    ),
                    'geometry', ST_AsGeoJSON(r.geometry)::json
                )
            )
        ) INTO result
        FROM pipeline_routes r
        WHERE r.project_id = project_id_param;
        
        RETURN result;
    END;
    $$ LANGUAGE plpgsql;
    """
    
    cur.execute(schema_sql)

def test_connection():
    """Test database connection and basic functionality"""
    try:
        conn = psycopg2.connect(
            host=DB_HOST,
            user=DB_USER,
            password=DB_PASSWORD,
            database=DB_NAME
        )
        
        with conn.cursor() as cur:
            # Test basic query
            cur.execute("SELECT COUNT(*) FROM pipeline_projects")
            count = cur.fetchone()[0]
            print(f"Connection successful! Found {count} projects in database.")
            
            # Test PostGIS
            cur.execute("SELECT PostGIS_Version()")
            version = cur.fetchone()[0]
            print(f"PostGIS version: {version}")
        
        conn.close()
        return True
    except Exception as e:
        print(f"Connection test failed: {e}")
        return False

def main():
    print("Setting up Pipeline Projects Database...")
    print("=" * 50)
    
    # Step 1: Create database
    print("Step 1: Creating database...")
    if not create_database():
        print("Failed to create database. Exiting.")
        return
    
    # Step 2: Setup tables and PostGIS
    print("\nStep 2: Setting up tables and PostGIS...")
    if not setup_tables():
        print("Failed to setup tables. Exiting.")
        return
    
    # Step 3: Test connection
    print("\nStep 3: Testing connection...")
    if test_connection():
        print("\n✅ Database setup completed successfully!")
        print(f"Database: {DB_NAME}")
        print(f"Host: {DB_HOST}")
        print("\nYou can now start the API server with: python pipeline_project_api.py")
    else:
        print("\n❌ Database setup completed but connection test failed.")
        print("Please check your database configuration.")

if __name__ == "__main__":
    main()
