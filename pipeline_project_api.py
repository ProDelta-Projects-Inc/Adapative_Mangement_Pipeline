from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import psycopg2
from psycopg2.extras import RealDictCursor
import os
import json
import xml.etree.ElementTree as ET
from werkzeug.utils import secure_filename
import re
from datetime import datetime

app = Flask(__name__)
# Configure CORS to allow all origins and methods
CORS(app, 
     origins=['*'],
     allow_headers=['Content-Type', 'Authorization'],
     methods=['GET', 'POST', 'PUT', 'DELETE', 'OPTIONS'])

# Load environment variables
from dotenv import load_dotenv
load_dotenv()

# Database configuration
DB_CONFIG = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'database': os.getenv('DB_NAME', 'genesis_llm_1_0'),
    'user': os.getenv('DB_USER', 'postgres'),
    'password': os.getenv('DB_PASSWORD', '')
}

UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'kml', 'kmz'}

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# Ensure upload directory exists
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def get_db_connection():
    """Get database connection"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        return conn
    except Exception as e:
        print(f"Database connection error: {e}")
        return None

def parse_kml_coordinates(kml_content):
    """Parse KML file and extract coordinates"""
    try:
        root = ET.fromstring(kml_content)
        coordinates = []
        
        # Handle different KML namespaces
        namespaces = {
            'kml': 'http://www.opengis.net/kml/2.2',
            'gx': 'http://www.google.com/kml/ext/2.2'
        }
        
        # Find all coordinate elements
        for coord_elem in root.iter():
            if coord_elem.tag.endswith('coordinates'):
                coord_text = coord_elem.text.strip()
                if coord_text:
                    # Parse coordinate string
                    coord_pairs = coord_text.replace('\n', ' ').replace('\t', ' ').split()
                    for pair in coord_pairs:
                        if ',' in pair:
                            parts = pair.split(',')
                            if len(parts) >= 2:
                                try:
                                    lon = float(parts[0])
                                    lat = float(parts[1])
                                    coordinates.append([lon, lat])
                                except ValueError:
                                    continue
        
        return coordinates
    except Exception as e:
        print(f"KML parsing error: {e}")
        return []

def coordinates_to_linestring_wkt(coordinates):
    """Convert coordinates to PostGIS LineString WKT format"""
    if not coordinates or len(coordinates) < 2:
        return None
    
    coord_pairs = [f"{lon} {lat}" for lon, lat in coordinates]
    wkt = f"LINESTRING({', '.join(coord_pairs)})"
    return wkt

@app.route('/api/projects', methods=['GET', 'POST'])
def handle_projects():
    if request.method == 'GET':
        # Get all projects
        conn = get_db_connection()
        if not conn:
            return jsonify({'error': 'Database connection failed'}), 500
        
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    SELECT p.*, 
                           COUNT(r.id) as route_count,
                           SUM(r.length_m) as total_length_m
                    FROM pipeline_projects p
                    LEFT JOIN pipeline_routes r ON p.id = r.project_id
                    GROUP BY p.id
                    ORDER BY p.created_at DESC
                """)
                projects = cur.fetchall()
                
                # Convert to regular dicts and handle decimals
                result = []
                for project in projects:
                    project_dict = dict(project)
                    if project_dict['total_length_m']:
                        project_dict['total_length_km'] = float(project_dict['total_length_m']) / 1000
                    else:
                        project_dict['total_length_km'] = 0
                    result.append(project_dict)
                
                return jsonify(result)
        except Exception as e:
            return jsonify({'error': str(e)}), 500
        finally:
            conn.close()
    
    elif request.method == 'POST':
        # Create new project
        data = request.get_json()
        
        required_fields = ['project_name', 'development_year', 'row_type', 'province_territory', 'pipeline_diameter']
        for field in required_fields:
            if field not in data:
                return jsonify({'error': f'Missing required field: {field}'}), 400
        
        conn = get_db_connection()
        if not conn:
            return jsonify({'error': 'Database connection failed'}), 500
        
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    INSERT INTO pipeline_projects (project_name, development_year, row_type, province_territory, pipeline_diameter, metadata)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    RETURNING *
                """, (data['project_name'], data['development_year'], data['row_type'], 
                      data['province_territory'], data['pipeline_diameter'], 
                      json.dumps(data)))
                
                project = cur.fetchone()
                conn.commit()
                
                return jsonify(dict(project)), 201
        except Exception as e:
            conn.rollback()
            return jsonify({'error': str(e)}), 500
        finally:
            conn.close()

@app.route('/api/projects/<int:project_id>/upload-kml', methods=['POST'])
def upload_kml(project_id):
    """Upload and process KML file for a project"""
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    
    if not allowed_file(file.filename):
        return jsonify({'error': 'Invalid file type. Only KML files allowed.'}), 400
    
    try:
        # Get optional route metadata from form data
        route_name = request.form.get('route_name', file.filename)
        route_description = request.form.get('route_description', '')
        option_number = request.form.get('option_number', '')
        
        # Read and parse KML content
        kml_content = file.read().decode('utf-8')
        coordinates = parse_kml_coordinates(kml_content)
        
        if not coordinates:
            return jsonify({'error': 'No valid coordinates found in KML file'}), 400
        
        # Convert to LineString WKT
        linestring_wkt = coordinates_to_linestring_wkt(coordinates)
        if not linestring_wkt:
            return jsonify({'error': 'Could not create valid LineString from coordinates'}), 400
        
        # Save to database
        conn = get_db_connection()
        if not conn:
            return jsonify({'error': 'Database connection failed'}), 500
        
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                # Check if project exists
                cur.execute("SELECT id FROM pipeline_projects WHERE id = %s", (project_id,))
                if not cur.fetchone():
                    return jsonify({'error': 'Project not found'}), 404
                
                # Insert route with metadata
                cur.execute("""
                    INSERT INTO pipeline_routes (project_id, route_name, route_description, option_number, geom, kml_filename)
                    VALUES (%s, %s, %s, %s, ST_GeomFromText(%s, 4326), %s)
                    RETURNING id, route_name, route_description, ST_AsGeoJSON(geom) as geojson, 
                             ST_Length(geom::geography) as length_m
                """, (project_id, route_name, route_description, option_number, linestring_wkt, file.filename))
                
                route = cur.fetchone()
                conn.commit()
                
                route_dict = dict(route)
                route_dict['geojson'] = json.loads(route_dict['geojson'])
                route_dict['length_km'] = float(route_dict['length_m']) / 1000 if route_dict['length_m'] else 0
                
                return jsonify({
                    'message': 'KML file uploaded successfully',
                    'route': route_dict,
                    'coordinates_count': len(coordinates)
                })
                
        except Exception as e:
            conn.rollback()
            return jsonify({'error': f'Database error: {str(e)}'}), 500
        finally:
            conn.close()
            
    except Exception as e:
        return jsonify({'error': f'File processing error: {str(e)}'}), 500

@app.route('/api/projects/<int:project_id>/routes/geojson', methods=['GET'])
def get_project_routes_geojson(project_id):
    """Get all routes for a project as GeoJSON"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database connection failed'}), 500
    
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT id, route_name, route_description, option_number, ST_AsGeoJSON(geom) as geojson,
                       length_m,
                       created_at
                FROM pipeline_routes 
                WHERE project_id = %s
                ORDER BY created_at
            """, (project_id,))
            
            routes = cur.fetchall()
            
            # Convert to GeoJSON FeatureCollection
            features = []
            for route in routes:
                geojson = json.loads(route['geojson'])
                feature = {
                    'type': 'Feature',
                    'properties': {
                        'id': route['id'],
                        'route_name': route['route_name'],
                        'route_description': route['route_description'],
                        'option_number': route['option_number'],
                        'length_m': float(route['length_m']) if route['length_m'] else 0,
                        'length_km': float(route['length_m']) / 1000 if route['length_m'] else 0,
                        'created_at': route['created_at'].isoformat() if route['created_at'] else None
                    },
                    'geometry': geojson
                }
                features.append(feature)
            
            return jsonify({
                'type': 'FeatureCollection',
                'features': features
            })
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

@app.route('/api/projects/<int:project_id>', methods=['GET', 'DELETE', 'PUT'])
def handle_project(project_id):
    if request.method == 'GET':
        # Get single project with routes
        conn = get_db_connection()
        if not conn:
            return jsonify({'error': 'Database connection failed'}), 500
        
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    SELECT p.*, 
                           COUNT(r.id) as route_count,
                           SUM(r.length_m) as total_length_m
                    FROM pipeline_projects p
                    LEFT JOIN pipeline_routes r ON p.id = r.project_id
                    WHERE p.id = %s
                    GROUP BY p.id
                """, (project_id,))
                
                project = cur.fetchone()
                if not project:
                    return jsonify({'error': 'Project not found'}), 404
                
                project_dict = dict(project)
                if project_dict['total_length_m']:
                    project_dict['total_length_km'] = float(project_dict['total_length_m']) / 1000
                else:
                    project_dict['total_length_km'] = 0
                
                return jsonify(project_dict)
        except Exception as e:
            return jsonify({'error': str(e)}), 500
        finally:
            conn.close()
    
    elif request.method == 'DELETE':
        # Delete project and all associated routes
        conn = get_db_connection()
        if not conn:
            return jsonify({'error': 'Database connection failed'}), 500
        
        try:
            with conn.cursor() as cur:
                # Delete routes first (foreign key constraint)
                cur.execute("DELETE FROM pipeline_routes WHERE project_id = %s", (project_id,))
                
                # Delete project
                cur.execute("DELETE FROM pipeline_projects WHERE id = %s", (project_id,))
                
                if cur.rowcount == 0:
                    return jsonify({'error': 'Project not found'}), 404
                
                conn.commit()
                return jsonify({'message': 'Project deleted successfully'})
                
        except Exception as e:
            conn.rollback()
            return jsonify({'error': str(e)}), 500
        finally:
            conn.close()
    
    elif request.method == 'PUT':
        # Update project
        data = request.get_json()
        if not data:
            return jsonify({'error': 'No data provided'}), 400
        
        print(f"PUT request data: {data}")  # Debug logging
        
        conn = get_db_connection()
        if not conn:
            return jsonify({'error': 'Database connection failed'}), 500
        
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                # Build dynamic update query based on provided fields
                update_fields = []
                values = []
                
                if 'project_name' in data:
                    update_fields.append('project_name = %s')
                    values.append(data['project_name'])
                
                if 'development_year' in data:
                    update_fields.append('development_year = %s')
                    values.append(data['development_year'])
                
                if 'row_type' in data:
                    update_fields.append('row_type = %s')
                    values.append(data['row_type'])
                
                if 'province_territory' in data:
                    update_fields.append('province_territory = %s')
                    values.append(data['province_territory'])
                
                if 'pipeline_diameter' in data:
                    update_fields.append('pipeline_diameter = %s')
                    values.append(data['pipeline_diameter'])
                
                # Store all additional fields in metadata JSON column (like before)
                update_fields.append('metadata = %s')
                values.append(json.dumps(data))
                
                if not update_fields:
                    return jsonify({'error': 'No valid fields to update'}), 400
                
                # Add updated_at timestamp
                update_fields.append('updated_at = CURRENT_TIMESTAMP')
                
                # Add project_id for WHERE clause
                values.append(project_id)
                
                query = f"""
                    UPDATE pipeline_projects 
                    SET {', '.join(update_fields)}
                    WHERE id = %s
                    RETURNING *
                """
                
                print(f"SQL Query: {query}")  # Debug logging
                print(f"Values: {values}")    # Debug logging
                
                cur.execute(query, values)
                updated_project = cur.fetchone()
                
                if not updated_project:
                    return jsonify({'error': 'Project not found'}), 404
                
                conn.commit()
                return jsonify(dict(updated_project))
                
        except Exception as e:
            print(f"PUT request error: {str(e)}")  # Debug logging
            conn.rollback()
            return jsonify({'error': str(e)}), 500
        finally:
            conn.close()

@app.route('/api/routes/<int:route_id>', methods=['DELETE', 'PUT'])
def handle_route(route_id):
    if request.method == 'DELETE':
        """Delete a specific route"""
        conn = get_db_connection()
        if not conn:
            return jsonify({'error': 'Database connection failed'}), 500
        
        try:
            with conn.cursor() as cur:
                # Check if route exists
                cur.execute("SELECT id, route_name FROM pipeline_routes WHERE id = %s", (route_id,))
                route = cur.fetchone()
                
                if not route:
                    return jsonify({'error': 'Route not found'}), 404
                
                # Delete the route
                cur.execute("DELETE FROM pipeline_routes WHERE id = %s", (route_id,))
                conn.commit()
                
                return jsonify({
                    'message': f'Route {route[1]} deleted successfully',
                    'deleted_route_id': route_id
                })
                
        except Exception as e:
            conn.rollback()
            return jsonify({'error': str(e)}), 500
        finally:
            conn.close()
    
    elif request.method == 'PUT':
        """Update route metadata (name, description, etc.)"""
        data = request.get_json()
        
        conn = get_db_connection()
        if not conn:
            return jsonify({'error': 'Database connection failed'}), 500
        
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                # Check if route exists
                cur.execute("SELECT id FROM pipeline_routes WHERE id = %s", (route_id,))
                if not cur.fetchone():
                    return jsonify({'error': 'Route not found'}), 404
                
                # Update route metadata
                update_fields = []
                update_values = []
                
                if 'route_name' in data:
                    update_fields.append('route_name = %s')
                    update_values.append(data['route_name'])
                
                if 'route_description' in data:
                    update_fields.append('route_description = %s')
                    update_values.append(data['route_description'])
                
                if 'option_number' in data:
                    update_fields.append('option_number = %s')
                    update_values.append(data['option_number'])
                
                if not update_fields:
                    return jsonify({'error': 'No valid fields to update'}), 400
                
                # Add updated_at timestamp
                update_fields.append('updated_at = CURRENT_TIMESTAMP')
                update_values.append(route_id)
                
                query = f"UPDATE pipeline_routes SET {', '.join(update_fields)} WHERE id = %s RETURNING *"
                cur.execute(query, update_values)
                
                updated_route = cur.fetchone()
                conn.commit()
                
                return jsonify({
                    'message': 'Route updated successfully',
                    'route': dict(updated_route)
                })
                
        except Exception as e:
            conn.rollback()
            return jsonify({'error': str(e)}), 500
        finally:
            conn.close()

# =====================================================================================
# SAMPLE AREA GENERATION ENDPOINTS
# =====================================================================================

@app.route('/api/projects/<int:project_id>/routes/<int:route_id>/generate-sample-areas', methods=['POST'])
def generate_sample_areas(project_id, route_id):
    """Generate sample areas for a specific route"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database connection failed'}), 500
    
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            # Verify project and route exist
            cur.execute("""
                SELECT r.*, p.project_name, p.row_width_meters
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
            
            # Call PostGIS function to generate sample areas
            cur.execute("""
                SELECT * FROM generate_complete_sample_areas(%s, %s)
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
                'total_area_hectares': float(result['total_area_hectares']),
                'processing_time_seconds': float(result['processing_time_seconds']),
                'kp_interval_meters': kp_interval,
                'summary': result['summary_message']
            })
            
    except Exception as e:
        conn.rollback()
        return jsonify({'error': f'Sample area generation failed: {str(e)}'}), 500
    finally:
        conn.close()

@app.route('/api/projects/<int:project_id>/routes/<int:route_id>/sample-area-status', methods=['GET'])
def get_sample_area_status(project_id, route_id):
    """Get current status of sample area generation"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database connection failed'}), 500
    
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            # Get sample area generation status
            cur.execute("""
                SELECT * FROM get_sample_area_status(%s)
            """, (route_id,))
            
            status = cur.fetchone()
            
            if not status:
                return jsonify({
                    'status': 'not_started',
                    'progress_percent': 0,
                    'current_step': 'Sample area generation not started',
                    'kp_points': 0,
                    'sample_areas': 0
                })
            
            return jsonify({
                'status': status['status'],
                'progress_percent': status['progress_percent'],
                'current_step': status['current_step'],
                'kp_points': status['kp_points'],
                'sample_areas': status['sample_areas'],
                'started_at': status['started_at'].isoformat() if status['started_at'] else None,
                'estimated_completion': status['estimated_completion'].isoformat() if status['estimated_completion'] else None
            })
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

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

@app.route('/api/projects/<int:project_id>/routes/<int:route_id>/analysis-progress', methods=['GET'])
def get_analysis_progress(project_id, route_id):
    """Get real-time analysis progress for a route"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database connection failed'}), 500
    
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            # Get the latest progress for all analysis types
            cur.execute("""
                SELECT 
                    analysis_type,
                    status,
                    progress_percent,
                    current_step,
                    completed_steps,
                    total_steps,
                    started_at,
                    completed_at,
                    error_message
                FROM pipeline_analysis_progress 
                WHERE route_id = %s 
                ORDER BY analysis_type, created_at DESC
            """, (route_id,))
            
            progress_records = cur.fetchall()
            
            # Group by analysis type and get the latest for each
            progress_by_type = {}
            for record in progress_records:
                analysis_type = record['analysis_type']
                if analysis_type not in progress_by_type:
                    progress_by_type[analysis_type] = dict(record)
            
            # Calculate overall progress
            total_analyses = len(progress_by_type)
            completed_analyses = sum(1 for p in progress_by_type.values() if p['status'] == 'completed')
            overall_progress = (completed_analyses / total_analyses * 100) if total_analyses > 0 else 0
            
            return jsonify({
                'route_id': route_id,
                'overall_progress': overall_progress,
                'total_analyses': total_analyses,
                'completed_analyses': completed_analyses,
                'analysis_progress': progress_by_type,
                'is_complete': all(p['status'] == 'completed' for p in progress_by_type.values()),
                'has_errors': any(p['status'] == 'error' for p in progress_by_type.values())
            })
            
    except Exception as e:
        return jsonify({'error': f'Progress check failed: {str(e)}'}), 500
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

@app.route('/api/projects/<int:project_id>/routes', methods=['GET'])
def get_project_routes_list(project_id):
    """Get list of routes for a project (for route selection)"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database connection failed'}), 500
    
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT id, route_name, option_number, length_km, total_kp_points, analysis_ready,
                       created_at
                FROM pipeline_routes 
                WHERE project_id = %s
                ORDER BY option_number, created_at
            """, (project_id,))
            
            routes = cur.fetchall()
            
            return jsonify({
                'project_id': project_id,
                'routes': [dict(route) for route in routes]
            })
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

# =====================================================================================
# KP POINTS AND ANALYSIS DATA ENDPOINTS
# =====================================================================================

@app.route('/api/projects/<int:project_id>/routes/<int:route_id>/kp-points', methods=['GET'])
def get_route_kp_points(project_id, route_id):
    """Get KP points for a specific route"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database connection failed'}), 500
    
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT 
                    kp.id,
                    kp.kp_value,
                    kp.kp_formatted,
                    kp.distance_from_start,
                    ST_X(ST_Transform(kp.geom_albers, 4326)) as longitude,
                    ST_Y(ST_Transform(kp.geom_albers, 4326)) as latitude,
                    
                    -- Vector analysis data (pipeline direction and deflection)
                    va.azimuth_degrees,
                    va.deflection_angle,
                    va.area_hectares,
                    
                    -- Terrain analysis data (elevation, slope, slope aspect)
                    -- Join terrain analysis by matching route_id, project_id, and kp_value
                    ta.elevation_m,
                    ta.slope_degrees,
                    ta.slope_aspect_degrees
                FROM pipeline_kp_points kp
                LEFT JOIN pipeline_vector_analysis va ON kp.id = va.kp_point_id
                LEFT JOIN pipeline_terrain_analysis ta ON kp.id = ta.kp_point_id
                WHERE kp.project_id = %s AND kp.route_id = %s
                ORDER BY kp.kp_value
            """, (project_id, route_id))
            
            kp_points = cur.fetchall()
            
            # Debug: Check what's in the terrain analysis table for this route
            cur.execute("""
                SELECT COUNT(*) as total_terrain_records,
                       MIN(kp_value) as min_kp, 
                       MAX(kp_value) as max_kp,
                       COUNT(CASE WHEN elevation_m IS NOT NULL THEN 1 END) as records_with_elevation,
                       COUNT(DISTINCT project_id) as distinct_projects,
                       COUNT(DISTINCT route_id) as distinct_routes
                FROM pipeline_terrain_analysis 
                WHERE route_id = %s
            """, (route_id,))
            terrain_info = cur.fetchone()
            print(f"DEBUG: Terrain analysis table for route {route_id}: {dict(terrain_info)}")
            
            # Debug: Check if project_id matches
            cur.execute("""
                SELECT COUNT(*) as matching_records
                FROM pipeline_terrain_analysis 
                WHERE route_id = %s AND project_id = %s
            """, (route_id, project_id))
            matching_info = cur.fetchone()
            print(f"DEBUG: Terrain records matching project {project_id} and route {route_id}: {dict(matching_info)}")
            
            # Debug: Check terrain data availability in results
            terrain_points = [kp for kp in kp_points if kp['elevation_m'] is not None]
            print(f"DEBUG: Route {route_id} - Total KP points: {len(kp_points)}, With terrain data: {len(terrain_points)}")
            
            if len(terrain_points) > 0:
                elevations = [float(kp['elevation_m']) for kp in terrain_points if kp['elevation_m'] is not None]
                if elevations:
                    min_elev = min(elevations)
                    max_elev = max(elevations)
                    print(f"DEBUG: Route {route_id} - Elevation range: {min_elev:.1f}m to {max_elev:.1f}m (range: {max_elev-min_elev:.1f}m)")
            
            return jsonify({
                'project_id': project_id,
                'route_id': route_id,
                'kp_points': [dict(kp) for kp in kp_points],
                'total_points': len(kp_points),
                'terrain_points': len(terrain_points)
            })
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

@app.route('/api/projects/<int:project_id>/routes/<int:route_id>/vector-analysis', methods=['GET'])
def get_route_vector_analysis(project_id, route_id):
    """Get vector analysis data (deflection angles, azimuth) for a route"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database connection failed'}), 500
    
    # Get optional filters from query parameters
    min_deflection = request.args.get('min_deflection', type=float)
    max_spacing = request.args.get('max_spacing', type=float, default=250.0)  # 250m default
    
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            # Build query with optional filters
            query = """
                SELECT 
                    va.id,
                    va.kp_value,
                    va.azimuth_degrees,
                    va.deflection_angle,
                    va.area_hectares,
                    kp.kp_formatted,
                    ST_X(ST_Transform(kp.geom_albers, 4326)) as longitude,
                    ST_Y(ST_Transform(kp.geom_albers, 4326)) as latitude
                FROM pipeline_vector_analysis va
                JOIN pipeline_kp_points kp ON va.kp_point_id = kp.id
                WHERE va.project_id = %s AND va.route_id = %s
            """
            
            params = [project_id, route_id]
            
            # Add deflection angle filter if specified
            if min_deflection is not None:
                query += " AND va.deflection_angle >= %s"
                params.append(min_deflection)
            
            query += " ORDER BY va.kp_value"
            
            cur.execute(query, params)
            analysis_data = cur.fetchall()
            
            # Apply spacing filter (every 250m or based on max_spacing)
            if max_spacing and analysis_data:
                filtered_data = []
                last_distance = -max_spacing  # Ensure first point is included
                
                for point in analysis_data:
                    current_distance = point['kp_value'] * 1000  # Convert km to meters
                    if current_distance - last_distance >= max_spacing:
                        filtered_data.append(point)
                        last_distance = current_distance
                
                analysis_data = filtered_data
            
            return jsonify({
                'project_id': project_id,
                'route_id': route_id,
                'vector_analysis': [dict(point) for point in analysis_data],
                'total_points': len(analysis_data),
                'filters': {
                    'min_deflection': min_deflection,
                    'max_spacing_m': max_spacing
                }
            })
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

# =====================================================================================
# HTML FILE SERVING (for CORS compatibility)
# =====================================================================================

@app.route('/')
def index():
    """Serve the main pipeline analysis page"""
    return send_from_directory('.', 'Pipeline_Analysis_R1.html')

@app.route('/pipeline_frontend.html')
def frontend():
    """Serve the pipeline frontend"""
    return send_from_directory('.', 'pipeline_frontend.html')

@app.route('/<path:filename>')
def serve_static_files(filename):
    """Serve HTML, CSS, JS and other static files"""
    try:
        return send_from_directory('.', filename)
    except:
        return "File not found", 404

@app.route('/api/projects/<int:project_id>/routes/<int:route_id>/run-terrain-analysis', methods=['POST'])
def run_terrain_analysis(project_id, route_id):
    """Run terrain analysis (elevation, slope, slope_aspect) using NTS catalog"""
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
            
            # Get sampling parameters from request
            data = request.get_json() or {}
            sample_interval_meters = data.get('sample_interval_meters', 100.0)  # Default 100m for testing
            
            # Call Genesis LLM terrain analysis function
            cur.execute("""
                SELECT * FROM genesis_terrain_sampling_analysis(%s, %s)
            """, (route_id, sample_interval_meters))
            
            result = cur.fetchone()
            conn.commit()
            
            return jsonify({
                'success': result['success'],
                'project_id': project_id,
                'route_id': route_id,
                'route_name': route['route_name'],
                'project_name': route['project_name'],
                'sample_points_created': result['sample_points_created'],
                'nts_tiles_used': result['nts_tiles_used'],
                'elevation_samples': result['elevation_samples'],
                'slope_samples': result['slope_samples'],
                'slope_aspect_samples': result['slope_aspect_samples'],
                'processing_time_seconds': result['processing_time_seconds'],
                'summary_message': result['summary_message']
            })
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

@app.route('/api/health', methods=['GET'])
def health_check():
    return jsonify({'status': 'healthy', 'timestamp': datetime.now().isoformat()})

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5001)
