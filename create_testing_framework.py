#!/usr/bin/env python3
"""
Create a comprehensive testing framework for iterative development
"""
import psycopg2
from dotenv import load_dotenv
import os
import json

# Load environment variables
load_dotenv()

# Database configuration
DB_CONFIG = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'database': os.getenv('DB_NAME', 'genesis_llm_1_0'),
    'user': os.getenv('DB_USER', 'postgres'),
    'password': os.getenv('DB_PASSWORD', '')
}

def create_vector_analysis_function():
    """Create azimuth and deflection angle calculation function"""
    
    vector_analysis_function = """
-- =====================================================================================
-- VECTOR ANALYSIS: AZIMUTH AND DEFLECTION ANGLES
-- =====================================================================================

CREATE OR REPLACE FUNCTION calculate_vector_analysis(
    route_id_param INTEGER
)
RETURNS TABLE(
    analysis_complete BOOLEAN,
    points_analyzed INTEGER,
    avg_azimuth NUMERIC,
    max_deflection NUMERIC
) AS $$
DECLARE
    kp_record RECORD;
    prev_point GEOMETRY;
    current_point GEOMETRY;
    next_point GEOMETRY;
    azimuth_degrees NUMERIC;
    deflection_angle NUMERIC;
    points_count INTEGER := 0;
    progress_id INTEGER;
BEGIN
    -- Clear existing vector analysis for this route
    DELETE FROM pipeline_vector_analysis WHERE route_id = route_id_param;
    
    -- Create progress tracking
    INSERT INTO pipeline_analysis_progress (
        project_id, route_id, analysis_type, status, current_step, total_steps, started_at
    ) 
    SELECT project_id, route_id_param, 'vector_analysis', 'processing', 
           'Calculating azimuth and deflection angles...', 1, CURRENT_TIMESTAMP
    FROM pipeline_routes WHERE id = route_id_param
    RETURNING id INTO progress_id;
    
    -- Process each KP point in order
    FOR kp_record IN 
        SELECT * FROM pipeline_kp_points 
        WHERE route_id = route_id_param 
        ORDER BY kp_value
    LOOP
        current_point := kp_record.geom_albers;
        
        -- Get previous point for azimuth calculation
        SELECT geom_albers INTO prev_point
        FROM pipeline_kp_points 
        WHERE route_id = route_id_param AND kp_value < kp_record.kp_value
        ORDER BY kp_value DESC LIMIT 1;
        
        -- Get next point for deflection calculation
        SELECT geom_albers INTO next_point
        FROM pipeline_kp_points 
        WHERE route_id = route_id_param AND kp_value > kp_record.kp_value
        ORDER BY kp_value ASC LIMIT 1;
        
        -- Calculate azimuth (bearing from previous point to current point)
        IF prev_point IS NOT NULL THEN
            azimuth_degrees := degrees(ST_Azimuth(prev_point, current_point));
            -- Normalize to 0-360 degrees
            IF azimuth_degrees < 0 THEN
                azimuth_degrees := azimuth_degrees + 360;
            END IF;
        ELSE
            azimuth_degrees := NULL; -- First point has no previous point
        END IF;
        
        -- Calculate deflection angle (change in direction)
        deflection_angle := NULL;
        IF prev_point IS NOT NULL AND next_point IS NOT NULL THEN
            DECLARE
                azimuth_in NUMERIC;
                azimuth_out NUMERIC;
            BEGIN
                azimuth_in := degrees(ST_Azimuth(prev_point, current_point));
                azimuth_out := degrees(ST_Azimuth(current_point, next_point));
                
                -- Calculate deflection angle
                deflection_angle := azimuth_out - azimuth_in;
                
                -- Normalize to -180 to +180 degrees
                WHILE deflection_angle > 180 LOOP
                    deflection_angle := deflection_angle - 360;
                END LOOP;
                WHILE deflection_angle < -180 LOOP
                    deflection_angle := deflection_angle + 360;
                END LOOP;
                
                -- Take absolute value for analysis
                deflection_angle := ABS(deflection_angle);
            END;
        END IF;
        
        -- Get sample area for this KP point
        DECLARE
            sample_area_hectares NUMERIC;
        BEGIN
            SELECT area_hectares INTO sample_area_hectares
            FROM pipeline_sample_areas 
            WHERE route_id = route_id_param AND kp_point_id = kp_record.id;
        END;
        
        -- Insert vector analysis result
        INSERT INTO pipeline_vector_analysis (
            project_id, route_id, kp_point_id, kp_value,
            azimuth_degrees, deflection_angle, segment_length_m, area_hectares
        ) VALUES (
            kp_record.project_id, route_id_param, kp_record.id, kp_record.kp_value,
            azimuth_degrees, deflection_angle, 10.0, -- 10m segments
            COALESCE(sample_area_hectares, 0)
        );
        
        points_count := points_count + 1;
    END LOOP;
    
    -- Update progress to completed
    UPDATE pipeline_analysis_progress 
    SET status = 'completed',
        completed_steps = 1,
        progress_percent = 100,
        current_step = 'Vector analysis complete: ' || points_count || ' points analyzed',
        completed_at = CURRENT_TIMESTAMP
    WHERE id = progress_id;
    
    -- Return summary statistics
    RETURN QUERY 
    SELECT 
        TRUE,
        points_count,
        (SELECT AVG(azimuth_degrees) FROM pipeline_vector_analysis WHERE route_id = route_id_param AND azimuth_degrees IS NOT NULL),
        (SELECT MAX(deflection_angle) FROM pipeline_vector_analysis WHERE route_id = route_id_param AND deflection_angle IS NOT NULL);
END;
$$ LANGUAGE plpgsql;

COMMENT ON FUNCTION calculate_vector_analysis IS 'Calculate azimuth and deflection angles for pipeline route';
"""
    
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        conn.autocommit = True
        
        with conn.cursor() as cur:
            cur.execute(vector_analysis_function)
            print("✅ Created vector analysis function")
        
        conn.close()
        
    except Exception as e:
        print(f"❌ Error creating vector analysis function: {e}")

def create_comprehensive_analysis_function():
    """Create master function that runs all analysis types"""
    
    master_function = """
-- =====================================================================================
-- MASTER ANALYSIS FUNCTION - RUNS ALL ANALYSIS TYPES
-- =====================================================================================

CREATE OR REPLACE FUNCTION run_comprehensive_analysis(
    route_id_param INTEGER,
    kp_interval_meters NUMERIC DEFAULT 10.0
)
RETURNS TABLE(
    success BOOLEAN,
    kp_points_created INTEGER,
    sample_areas_created INTEGER,
    vector_analysis_points INTEGER,
    total_area_hectares NUMERIC,
    avg_azimuth_degrees NUMERIC,
    max_deflection_degrees NUMERIC,
    processing_time_seconds NUMERIC,
    summary_message TEXT
) AS $$
DECLARE
    sample_result RECORD;
    vector_result RECORD;
    start_time TIMESTAMP;
    route_name VARCHAR;
    total_time NUMERIC;
BEGIN
    start_time := CURRENT_TIMESTAMP;
    
    -- Get route name
    SELECT COALESCE(r.route_name, 'Route ' || r.id) INTO route_name
    FROM pipeline_routes r WHERE r.id = route_id_param;
    
    RAISE NOTICE 'Starting comprehensive analysis for route: %', route_name;
    
    -- Step 1: Generate sample areas (if not already done)
    SELECT * INTO sample_result 
    FROM generate_complete_sample_areas(route_id_param, kp_interval_meters);
    
    RAISE NOTICE 'Sample areas complete: % KP points, % sample areas', 
                 sample_result.kp_points_created, sample_result.sample_areas_created;
    
    -- Step 2: Calculate vector analysis (azimuth and deflection)
    SELECT * INTO vector_result 
    FROM calculate_vector_analysis(route_id_param);
    
    RAISE NOTICE 'Vector analysis complete: % points analyzed', vector_result.points_analyzed;
    
    -- Calculate total processing time
    total_time := EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - start_time));
    
    -- Return comprehensive results
    RETURN QUERY SELECT 
        TRUE,
        sample_result.kp_points_created,
        sample_result.sample_areas_created,
        vector_result.points_analyzed,
        sample_result.total_area_hectares,
        vector_result.avg_azimuth,
        vector_result.max_deflection,
        total_time,
        'Comprehensive analysis completed for ' || route_name || ': ' ||
        sample_result.kp_points_created || ' KP points, ' ||
        sample_result.sample_areas_created || ' sample areas, ' ||
        'avg azimuth ' || ROUND(COALESCE(vector_result.avg_azimuth, 0)::numeric, 1) || '°, ' ||
        'max deflection ' || ROUND(COALESCE(vector_result.max_deflection, 0)::numeric, 1) || '°';
END;
$$ LANGUAGE plpgsql;

COMMENT ON FUNCTION run_comprehensive_analysis IS 'Master function to run all pipeline analysis types';
"""
    
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        conn.autocommit = True
        
        with conn.cursor() as cur:
            cur.execute(master_function)
            print("✅ Created comprehensive analysis function")
        
        conn.close()
        
    except Exception as e:
        print(f"❌ Error creating comprehensive analysis function: {e}")

def create_test_runner():
    """Create a simple test runner function"""
    
    test_function = """
-- =====================================================================================
-- TEST RUNNER FUNCTION
-- =====================================================================================

CREATE OR REPLACE FUNCTION test_analysis_pipeline(
    test_route_id INTEGER DEFAULT 4
)
RETURNS TABLE(
    test_name TEXT,
    success BOOLEAN,
    result_summary TEXT,
    execution_time_seconds NUMERIC
) AS $$
DECLARE
    start_time TIMESTAMP;
    end_time TIMESTAMP;
    test_result RECORD;
BEGIN
    -- Test 1: Sample Area Generation
    start_time := CURRENT_TIMESTAMP;
    
    BEGIN
        SELECT * INTO test_result FROM generate_complete_sample_areas(test_route_id, 10.0);
        end_time := CURRENT_TIMESTAMP;
        
        RETURN QUERY SELECT 
            'Sample Area Generation'::TEXT,
            test_result.success,
            test_result.summary_message,
            EXTRACT(EPOCH FROM (end_time - start_time));
    EXCEPTION WHEN OTHERS THEN
        RETURN QUERY SELECT 
            'Sample Area Generation'::TEXT,
            FALSE,
            'ERROR: ' || SQLERRM,
            EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - start_time));
    END;
    
    -- Test 2: Vector Analysis
    start_time := CURRENT_TIMESTAMP;
    
    BEGIN
        SELECT * INTO test_result FROM calculate_vector_analysis(test_route_id);
        end_time := CURRENT_TIMESTAMP;
        
        RETURN QUERY SELECT 
            'Vector Analysis'::TEXT,
            test_result.analysis_complete,
            'Analyzed ' || test_result.points_analyzed || ' points, avg azimuth: ' || 
            ROUND(COALESCE(test_result.avg_azimuth, 0)::numeric, 1) || '°',
            EXTRACT(EPOCH FROM (end_time - start_time));
    EXCEPTION WHEN OTHERS THEN
        RETURN QUERY SELECT 
            'Vector Analysis'::TEXT,
            FALSE,
            'ERROR: ' || SQLERRM,
            EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - start_time));
    END;
    
    -- Test 3: Comprehensive Analysis
    start_time := CURRENT_TIMESTAMP;
    
    BEGIN
        SELECT * INTO test_result FROM run_comprehensive_analysis(test_route_id, 10.0);
        end_time := CURRENT_TIMESTAMP;
        
        RETURN QUERY SELECT 
            'Comprehensive Analysis'::TEXT,
            test_result.success,
            test_result.summary_message,
            EXTRACT(EPOCH FROM (end_time - start_time));
    EXCEPTION WHEN OTHERS THEN
        RETURN QUERY SELECT 
            'Comprehensive Analysis'::TEXT,
            FALSE,
            'ERROR: ' || SQLERRM,
            EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - start_time));
    END;
END;
$$ LANGUAGE plpgsql;

COMMENT ON FUNCTION test_analysis_pipeline IS 'Test runner for all analysis functions';
"""
    
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        conn.autocommit = True
        
        with conn.cursor() as cur:
            cur.execute(test_function)
            print("✅ Created test runner function")
        
        conn.close()
        
    except Exception as e:
        print(f"❌ Error creating test runner function: {e}")

def update_api_endpoint():
    """Add new API endpoint for comprehensive analysis"""
    
    api_code = '''
# Add this to pipeline_project_api.py after the existing sample area endpoint

@app.route('/api/projects/<int:project_id>/routes/<int:route_id>/run-comprehensive-analysis', methods=['POST'])
def run_comprehensive_analysis(project_id, route_id):
    """Run comprehensive analysis including sample areas, vector analysis, etc."""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database connection failed'}), 500
    
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            # Verify project and route exist
            cur.execute("""
                SELECT r.*, p.project_name
                FROM pipeline_routes r
                JOIN pipeline_projects p ON r.project_id = p.id
                WHERE r.id = %s AND p.id = %s
            """, (route_id, project_id))
            
            route = cur.fetchone()
            if not route:
                return jsonify({'error': 'Route not found'}), 404
            
            # Get KP interval from request (default 10m)
            data = request.get_json() or {}
            kp_interval = data.get('kp_interval_meters', 10.0)
            
            # Call comprehensive analysis function
            cur.execute("""
                SELECT * FROM run_comprehensive_analysis(%s, %s)
            """, (route_id, kp_interval))
            
            result = cur.fetchone()
            conn.commit()
            
            return jsonify({
                'success': result['success'],
                'project_id': project_id,
                'route_id': route_id,
                'route_name': route['route_name'],
                'project_name': route['project_name'],
                'kp_points_created': result['kp_points_created'],
                'sample_areas_created': result['sample_areas_created'],
                'vector_analysis_points': result['vector_analysis_points'],
                'total_area_hectares': float(result['total_area_hectares']),
                'avg_azimuth_degrees': float(result['avg_azimuth_degrees']) if result['avg_azimuth_degrees'] else None,
                'max_deflection_degrees': float(result['max_deflection_degrees']) if result['max_deflection_degrees'] else None,
                'processing_time_seconds': float(result['processing_time_seconds']),
                'kp_interval_meters': kp_interval,
                'summary': result['summary_message']
            })
            
    except Exception as e:
        conn.rollback()
        return jsonify({'error': f'Comprehensive analysis failed: {str(e)}'}), 500
    finally:
        conn.close()

@app.route('/api/test/analysis-pipeline/<int:route_id>', methods=['GET'])
def test_analysis_pipeline(route_id):
    """Test endpoint for running analysis pipeline tests"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database connection failed'}), 500
    
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT * FROM test_analysis_pipeline(%s)", (route_id,))
            results = cur.fetchall()
            
            return jsonify({
                'test_results': [dict(result) for result in results],
                'total_tests': len(results),
                'passed_tests': sum(1 for r in results if r['success']),
                'failed_tests': sum(1 for r in results if not r['success'])
            })
            
    except Exception as e:
        return jsonify({'error': f'Test execution failed: {str(e)}'}), 500
    finally:
        conn.close()
'''
    
    print("📋 API Endpoint Code to Add:")
    print("=" * 50)
    print(api_code)
    print("=" * 50)

if __name__ == '__main__':
    print("Creating comprehensive testing framework...")
    print("\n1. Creating vector analysis function...")
    create_vector_analysis_function()
    
    print("\n2. Creating comprehensive analysis function...")
    create_comprehensive_analysis_function()
    
    print("\n3. Creating test runner...")
    create_test_runner()
    
    print("\n4. API endpoint code:")
    update_api_endpoint()
    
    print("\n✅ Testing framework created!")
    print("\nNext steps:")
    print("1. Add the API endpoint code to pipeline_project_api.py")
    print("2. Update the frontend to use the new comprehensive analysis endpoint")
    print("3. Test with: SELECT * FROM test_analysis_pipeline(4);")
