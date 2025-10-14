# Pipeline Route Management System

A comprehensive web-based system for pipeline route planning, analysis, and comparison.

## Quick Start

1. **Start the API Server**:
   ```bash
   start_fixed_system.bat
   ```

2. **Open the Frontend**:
   - Open `pipeline_frontend.html` in your browser
   - Fill out project details and upload KML routes

3. **View Dashboards**:
   - `dashboard_fresh.html` - Terrain analysis dashboard
   - `pipeline_overview.html` - Route comparison dashboard

## System Components

- **Data Entry**: `pipeline_frontend.html` - Project creation and KML upload
- **API Server**: `pipeline_project_api.py` - Flask API on port 5000
- **Database**: PostgreSQL with PostGIS for spatial data
- **Dashboards**: Analysis and comparison interfaces

## Requirements

- PostgreSQL with PostGIS extension
- Python 3.7+ with Flask, psycopg2, python-dotenv
- Modern web browser

See `PROJECT_STRUCTURE.md` for detailed documentation.