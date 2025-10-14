# Pipeline Route Analysis MVP - Technical Specification

## Project Overview

### Purpose
Build an MVP web application that allows users to upload KML files containing pipeline routes, process them through automated spatial analysis, and store results in a PostGIS database for ongoing analysis and dashboard visualization.

### Key Features
- Upload and process KML files with multiple pipeline routes
- Side-by-side route comparison
- Automated spatial analysis workflow (originally developed in QGIS)
- Integration with existing CSV workflow data
- Raster sampling with statistical analysis (min, max, mean, median, range)
- Living PostGIS database for continuous analytics
- Dashboard integration for client analysis

---

## Technology Stack Recommendation

### Core Philosophy
**Build everything in PostGIS** - Use the database as the central processing engine, with QGIS as the primary interface for development and QA/QC.

### Database (Primary Processing Engine)
- **PostGIS** (PostgreSQL with spatial extensions)
  - All spatial analysis performed in database
  - Acts as single source of truth
  - Accessible by both QGIS and web application
  - Local development, then deployed to team

### Development & QA/QC
- **QGIS Desktop**
  - Direct connection to PostGIS
  - Visual QA/QC of all data
  - Development of spatial workflows
  - Testing and validation

### Web Frontend
- **OpenLayers** (JavaScript mapping library)
  - Interactive web map display
  - Pipeline route visualization
  - Side-by-side comparison view
  - Layer toggling and styling
  - Integration with PostGIS via GeoServer or direct WMS/WFS

### Backend Processing (Minimal)
- **Python 3.x** (only for web interface needs):
  - KML file upload handling
  - Triggering PostGIS functions
  - API endpoints for web dashboard
  - GeoJSON/WMS endpoints for OpenLayers
  - File parsing before database insertion

### Architecture Benefits
- All analysis logic lives in PostGIS (accessible to QGIS and web)
- Single source of truth for data
- Easy QA/QC through QGIS
- Team can connect once database is shared
- OpenLayers provides interactive web mapping
- Scalable and maintainable

### PostGIS to OpenLayers Connection
Two primary approaches:

**Option 1: Direct GeoJSON API**
- Python API returns GeoJSON from PostGIS queries
- OpenLayers consumes GeoJSON directly
- Simpler for MVP, good for moderate data volumes

**Option 2: GeoServer (OGC Standards)**
- GeoServer middleware between PostGIS and OpenLayers
- Provides WMS (Web Map Service) and WFS (Web Feature Service)
- Better for large datasets and complex styling
- Industry standard approach

**Recommendation for MVP**: Start with Option 1 (direct GeoJSON), migrate to Option 2 if needed for performance.

---

## Current Implementation Status

### What's Built
*[To be filled in with your existing codebase details]*
- Frontend components:
- Backend API:
- Database schema:

### What Needs to Be Built
- KML upload and parsing logic
- Python spatial analysis scripts (converted from QGIS workflow)
- PostGIS database schema for pipeline data
- Raster sampling and statistics calculation
- CSV data integration
- API endpoints for dashboard integration

---

## Data Flow Architecture

```
1. User uploads KML file via web interface
   ↓
2. Python parses KML and inserts into PostGIS (raw_uploads table)
   ↓
3. PostGIS triggers/functions process the data:
   - Geometric validation
   - Apply spatial rules
   - Raster sampling and statistics
   - Join with existing workflow data
   ↓
4. Results stored in PostGIS tables
   ↓
5. QGIS connects to PostGIS for QA/QC and visualization
   ↓
6. Web dashboard queries PostGIS for display
```

### Dual Interface Access
- **QGIS**: Full read/write access for development and QA/QC
- **Web App**: Read access for visualization, write access for uploads
- **Single Database**: All users/interfaces see the same data in real-time

### Local → Team Deployment
1. Build and test on local PostGIS instance
2. Export database schema and functions
3. Deploy to team server (cloud or on-premise)
4. Team connects QGIS and web app to shared database

---

## QGIS Workflow to Python Conversion

### Development Approach
**All spatial analysis will be converted to PostGIS SQL functions**, not Python scripts. This allows:
- Direct execution from QGIS
- Web app can call the same functions
- No code duplication
- Easier QA/QC and debugging

### Step-by-Step Process

*[This section will be populated as you walk through each QGIS step]*

#### Step 1: [Process Name]
**What You Did in QGIS:**
- [Description of QGIS tools/operations used]
- [Input data]
- [Output result]
- [Parameters used]

**PostGIS Function Implementation:**
```sql
-- SQL function that replicates the QGIS operation
CREATE OR REPLACE FUNCTION process_step_1(input_params)
RETURNS TABLE(...) AS $
BEGIN
    -- Implementation here
END;
$ LANGUAGE plpgsql;
```

**How to Test in QGIS:**
- Connect QGIS to PostGIS
- Run function via DB Manager or as a layer query
- Visualize results
- Compare with original QGIS workflow output

---

#### Step 2: [Process Name]
**What You Did in QGIS:**
- [Description]

**PostGIS Function Implementation:**
```sql
-- SQL function
```

**How to Test in QGIS:**
- [Testing steps]

---

## Local PostGIS Setup

### Installation Steps
1. Install PostgreSQL (version 12+)
2. Install PostGIS extension
3. Create database for pipeline project

```sql
-- Initial database setup
CREATE DATABASE pipeline_analysis;
\c pipeline_analysis
CREATE EXTENSION postgis;
CREATE EXTENSION postgis_raster; -- For raster operations
```

### QGIS Connection Setup
1. Open QGIS
2. Browser Panel → PostgreSQL → New Connection
3. Connection details:
   - Host: localhost
   - Port: 5432
   - Database: pipeline_analysis
   - Username: [your_username]
   - Password: [your_password]

### Testing Connection
- Load a PostGIS layer in QGIS
- Verify you can edit and save
- Test running SQL queries via DB Manager

## Database Schema

### Pipeline Routes Table
```sql
CREATE TABLE pipeline_routes (
    id SERIAL PRIMARY KEY,
    route_name VARCHAR(255),
    geom GEOMETRY(LineString, 4326),
    upload_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    metadata JSONB,
    -- Additional fields as needed
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_pipeline_routes_geom ON pipeline_routes USING GIST(geom);
```

### Raster Statistics Table
```sql
CREATE TABLE raster_statistics (
    id SERIAL PRIMARY KEY,
    route_id INTEGER REFERENCES pipeline_routes(id),
    raster_layer_name VARCHAR(255),
    min_value NUMERIC,
    max_value NUMERIC,
    mean_value NUMERIC,
    median_value NUMERIC,
    range_value NUMERIC,
    calculated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### CSV Workflow Data Integration
*[Schema to be defined based on your CSV structure]*

---

## Raster Sampling Requirements

### Statistical Outputs Needed
For each polygon/route segment:
- **Minimum**: Lowest raster value within polygon
- **Maximum**: Highest raster value within polygon
- **Mean**: Average raster value
- **Median**: Middle value of distribution
- **Range**: Maximum - Minimum

### Implementation Approach
```python
# Using rasterstats library
from rasterstats import zonal_stats

stats = zonal_stats(
    vectors=pipeline_geometry,
    raster=raster_path,
    stats=['min', 'max', 'mean', 'median', 'range']
)
```

---

## Rules and Business Logic

### Pipeline-Specific Rules
*[To be documented as you explain your QGIS rules]*

1. **Rule 1**: [Description]
   - Condition:
   - Action:
   - Implementation:

2. **Rule 2**: [Description]
   - Condition:
   - Action:
   - Implementation:

---

## Integration Points

### OpenLayers Web Map

#### Core Functionality
- Display pipeline routes from PostGIS
- Side-by-side comparison view (split screen or dual maps)
- Layer controls (toggle routes, basemaps, analysis layers)
- Click/hover for route attributes
- Zoom to extent of selected routes

#### Basic Implementation Structure
```javascript
// Initialize OpenLayers map
import Map from 'ol/Map';
import View from 'ol/View';
import {Vector as VectorLayer} from 'ol/layer';
import {Vector as VectorSource} from 'ol/source';
import GeoJSON from 'ol/format/GeoJSON';

// Fetch pipeline data from PostGIS via API
fetch('/api/pipeline-routes')
  .then(response => response.json())
  .then(geojson => {
    const vectorSource = new VectorSource({
      features: new GeoJSON().readFeatures(geojson, {
        featureProjection: 'EPSG:3857'
      })
    });
    
    const vectorLayer = new VectorLayer({
      source: vectorSource,
      style: pipelineStyleFunction
    });
    
    map.addLayer(vectorLayer);
  });
```

#### API Endpoints Needed
```python
# Python Flask/FastAPI endpoints
@app.get("/api/pipeline-routes")
def get_pipeline_routes():
    # Query PostGIS, return GeoJSON
    
@app.get("/api/pipeline-routes/{route_id}")
def get_single_route(route_id):
    # Query specific route
    
@app.get("/api/compare-routes")
def compare_routes(route_ids: list):
    # Return multiple routes for side-by-side comparison
```

#### PostGIS GeoJSON Query
```sql
-- Function to return GeoJSON directly from PostGIS
CREATE OR REPLACE FUNCTION get_routes_geojson()
RETURNS json AS $
    SELECT json_build_object(
        'type', 'FeatureCollection',
        'features', json_agg(ST_AsGeoJSON(t.*)::json)
    )
    FROM pipeline_routes t;
$ LANGUAGE sql;
```

### Existing Platform Integration
- Dashboard connection methodology
- API endpoints required
- Authentication/authorization considerations
- Data refresh frequency

### CSV Data Integration
- CSV file structure
- Join keys/relationships
- Update frequency
- Data validation rules

---

## MVP Scope and Deliverables

### Phase 1: Core Functionality
- [ ] KML file upload and parsing
- [ ] Basic geometric processing
- [ ] PostGIS database setup
- [ ] Simple route storage

### Phase 2: Analysis Pipeline
- [ ] Convert QGIS workflow to Python scripts
- [ ] Implement all business rules
- [ ] Raster sampling functionality
- [ ] Statistical calculations

### Phase 3: Integration
- [ ] CSV data integration
- [ ] Dashboard API endpoints
- [ ] Side-by-side comparison features
- [ ] Performance optimization

---

## Development Notes

### For Development Team
- This is an MVP - focus on functionality over perfection
- Code is built to demonstrate workflow and logic
- Architecture should allow for future scaling
- PostGIS database is the central integration point

### Known Limitations (Current Implementation)
*[Document any known issues or shortcuts in current code]*

---

## Next Steps

1. Document complete QGIS workflow step-by-step
2. Convert each step to Python/PostGIS
3. Define CSV data structure and join logic
4. Build API endpoints for dashboard
5. Test with sample KML files
6. Iterate based on team feedback

---

## Appendix

### Sample Data Formats

#### KML Structure
```xml
<!-- Example of expected KML format -->
```

#### CSV Structure
```csv
<!-- Example of workflow CSV structure -->
```

### Reference Links
- GeoPandas Documentation: https://geopandas.org/
- PostGIS Documentation: https://postgis.net/
- RasterStats Documentation: https://pythonhosted.org/rasterstats/

---

*Document Version: 0.1*  
*Last Updated: [Date]*  
*Author: [Your Name]*  
*For: Development Team Review*
