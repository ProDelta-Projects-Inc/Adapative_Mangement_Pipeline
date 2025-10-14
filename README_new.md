# Pipeline Route Analysis System

A web-based interface for managing and analyzing pipeline routes with PostGIS spatial database integration.

## Features

- **Interactive Map**: OpenLayers-based map visualization
- **Project Management**: Create and manage pipeline projects
- **KML Upload**: Upload and process KML route files
- **PostGIS Integration**: Spatial database for route storage and analysis
- **Route Visualization**: Display routes with length calculations
- **API Backend**: Flask REST API for data management

## Quick Start

### 1. Database Setup
```bash
# Install PostgreSQL with PostGIS extension
# Update database credentials in .env file or setup_database.py

# Initialize database
python setup_database.py
```

### 2. Start API Server
```bash
# Install dependencies
pip install -r requirements.txt

# Start the API server
python pipeline_project_api.py
# OR use the batch file
start_api.bat
```

### 3. Open Frontend
Open `pipeline_frontend.html` in your web browser

## API Endpoints

- `GET /api/projects` - List all projects
- `POST /api/projects` - Create new project
- `GET /api/projects/{id}` - Get project details
- `POST /api/projects/{id}/upload-kml` - Upload KML route
- `GET /api/projects/{id}/routes/geojson` - Get routes as GeoJSON

## Workflow

1. **Create Project**: Fill in project details (name, year, ROW type, province, diameter)
2. **Save Project**: Click "Save Project" to store in PostGIS database
3. **Upload KML**: Upload KML files containing route polylines
4. **View Routes**: Routes automatically display on the map with length calculations
5. **Analyze**: Use the interface tools for route analysis and comparison

## Core Files

- `pipeline_frontend.html` - Main frontend interface
- `pipeline_project_api.py` - Flask API server
- `setup_database.py` - Database initialization
- `pipeline_project_schema.sql` - Database schema
- `assets/pipeline_frontend.js` - Frontend JavaScript
- `assets/pipeline_frontend.css` - Frontend styling

## Database Configuration

Update your database credentials in the API file or create a `.env` file:

```
DB_HOST=localhost
DB_USER=postgres
DB_PASSWORD=your_password_here
```

## Testing

1. Start the API server: `python pipeline_project_api.py`
2. Open `pipeline_frontend.html` in a web browser
3. Create a test project and upload a KML file
4. Verify routes display correctly on the map
