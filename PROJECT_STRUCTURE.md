# Pipeline Project Structure

## Core Application Files

### Frontend Pages
- **`pipeline_frontend.html`** - Main data entry interface (OpenLayers-based)
  - Project form with metadata fields
  - KML file upload functionality
  - Route visualization on interactive map
  - Connected to PostgreSQL via API

- **`dashboard_fresh.html`** - Analysis dashboard (Leaflet-based)
  - Terrain profile visualization
  - KP range controls and data summary
  - Route analysis display

- **`pipeline_overview.html`** - Route comparison dashboard
  - Side-by-side route comparison
  - Radar plots for route metrics
  - Route selection and analysis tools

### Backend & Database
- **`pipeline_project_api.py`** - Flask API server (port 5000)
  - `/api/projects` - Project CRUD operations
  - `/api/projects/{id}/upload-kml` - KML file processing
  - `/api/projects/{id}/routes/geojson` - Route data serving
  - PostGIS integration for spatial data

- **`pipeline_project_schema.sql`** - Main database schema
  - `pipeline_projects` table - Project metadata
  - `pipeline_routes` table - KML route geometries
  - `route_analysis` table - Analysis results
  - PostGIS spatial functions and triggers

- **`postgis_analysis_functions.sql`** - Advanced spatial analysis functions
  - Terrain sampling and statistics
  - Route comparison algorithms
  - Spatial data processing utilities

### Configuration & Setup
- **`.env`** - Database connection configuration
- **`requirements.txt`** - Python dependencies
- **`setup_database.py`** - Database initialization script
- **`.gitignore`** - Version control exclusions

### Assets
- **`assets/`** directory contains:
  - `pipeline_frontend.js` - Main frontend JavaScript
  - `pipeline_frontend.css` - Frontend styling
  - `custom.css` - Dashboard styling
  - Additional CSS/JS files for dashboards

### Data
- **`data/`** directory contains:
  - Sample KML files
  - CSV data files
  - Test datasets

### Startup Scripts
- **`start_fixed_system.bat`** - Start API server
- **`start_api.bat`** - Alternative API startup
- **`start_pipeline_system.bat`** - Full system startup
- **`start_server.bat`** - General server startup

### Documentation
- **`pipeline_mvp_spec.md`** - MVP specification and requirements
- **`SERVER_INSTRUCTIONS.txt`** - Server setup instructions
- **`README_new.md`** - Updated project documentation

## Data Flow Architecture

```
1. Data Entry (pipeline_frontend.html)
   ↓ Form submission & KML upload
2. API Processing (pipeline_project_api.py)
   ↓ Data validation & storage
3. PostGIS Database (PostgreSQL)
   ↓ Spatial analysis & retrieval
4. Dashboard Display (dashboard_fresh.html, pipeline_overview.html)
```

## Next Steps for Integration

To connect the data entry system to the dashboard pages:

1. **API Endpoints**: Extend `pipeline_project_api.py` with endpoints for:
   - Route analysis data
   - Terrain profile data
   - Comparative metrics

2. **Dashboard Integration**: Update dashboard JavaScript to:
   - Fetch project data from API
   - Display route options in dropdowns
   - Load spatial data for visualization

3. **Data Pipeline**: Implement analysis workflows to:
   - Process uploaded KML routes
   - Generate terrain profiles
   - Calculate comparative metrics
   - Store results for dashboard consumption
