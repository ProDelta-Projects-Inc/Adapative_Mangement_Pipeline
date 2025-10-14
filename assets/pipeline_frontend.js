// Pipeline Frontend JavaScript with OpenLayers
class PipelineMapApp {
    constructor() {
        this.map = null;
        this.routeLayers = {};
        this.currentRoutes = [];
        this.currentProject = null;
        this.apiBaseUrl = 'http://localhost:5001/api';
        this.init();
    }

    init() {
        this.initializeMap();
        this.setupEventListeners();
        this.checkAPIHealth();
        this.loadExistingProjects();
        // Sample routes removed - will be loaded from PostGIS
    }

    initializeMap() {
        console.log('Initializing OpenLayers map...');
        
        // Update debug info
        this.updateDebugInfo('ol-status', typeof ol !== 'undefined' ? 'Loaded' : 'Not loaded');
        this.updateDebugInfo('map-status', 'Initializing...');
        
        // Check if map container exists
        const mapContainer = document.getElementById('map');
        if (!mapContainer) {
            console.error('Map container with id "map" not found!');
            this.updateDebugInfo('map-status', 'ERROR: Container not found');
            return;
        }
        
        console.log('Map container found:', mapContainer);
        console.log('Container dimensions:', mapContainer.offsetWidth, 'x', mapContainer.offsetHeight);
        this.updateDebugInfo('container-size', `${mapContainer.offsetWidth} x ${mapContainer.offsetHeight}`);
        
        try {
            // Initialize OpenLayers map
            this.map = new ol.Map({
                target: 'map',
                layers: [
                    // Base layer - OpenStreetMap
                    new ol.layer.Tile({
                        source: new ol.source.OSM()
                    })
                ],
                view: new ol.View({
                    center: ol.proj.fromLonLat([-123.1, 49.25]), // Vancouver area coordinates
                    zoom: 12
                })
                // Remove controls for now - will add them back if needed
            });

            console.log('Map initialized successfully');
            console.log('Map object:', this.map);
            this.updateDebugInfo('map-status', 'Map created successfully');

            // Add map click handler
            this.map.on('click', (evt) => {
                this.handleMapClick(evt);
            });
            
            // Force map to update size after multiple delays
            setTimeout(() => {
                this.map.updateSize();
                console.log('Map size updated (500ms)');
                console.log('Container dimensions at 500ms:', mapContainer.offsetWidth, 'x', mapContainer.offsetHeight);
            }, 500);
            
            setTimeout(() => {
                this.map.updateSize();
                this.map.render();
                console.log('Map size updated and rendered (1000ms)');
                console.log('Final container dimensions:', mapContainer.offsetWidth, 'x', mapContainer.offsetHeight);
            }, 1000);
            
            setTimeout(() => {
                this.map.updateSize();
                this.map.render();
                console.log('Final map refresh (2000ms)');
            }, 2000);
            
            // Add window resize listener
            window.addEventListener('resize', () => {
                if (this.map) {
                    this.map.updateSize();
                }
            });
            
        } catch (error) {
            console.error('Error initializing map:', error);
            this.updateDebugInfo('map-status', 'ERROR: ' + error.message);
        }
    }

    updateDebugInfo(elementId, text) {
        const element = document.getElementById(elementId);
        if (element) {
            element.textContent = text;
        }
    }

    setupEventListeners() {
        // Map view selector
        const mapViewSelector = document.getElementById('map-view-selector');
        mapViewSelector.addEventListener('change', (e) => {
            this.changeBaseLayer(e.target.value);
        });

        // File upload handler (now in modal)
        const kmlUpload = document.getElementById('upload-kml');
        if (kmlUpload) {
            kmlUpload.addEventListener('change', (e) => {
                this.handleKMLUpload(e);
            });
        }

        // Refresh map button
        const refreshMapBtn = document.getElementById('refresh-map-btn');
        refreshMapBtn.addEventListener('click', () => {
            this.refreshMap();
        });

        // Reload routes button
        const reloadRoutesBtn = document.getElementById('reload-routes-btn');
        reloadRoutesBtn.addEventListener('click', async () => {
            if (this.currentProject) {
                console.log('Manually reloading routes for project:', this.currentProject.id);
                
                // Test API call directly
                try {
                    const response = await fetch(`${this.apiBaseUrl}/projects/${this.currentProject.id}/routes/geojson`);
                    const data = await response.json();
                    console.log('API Response:', data);
                    console.log('Features count:', data.features ? data.features.length : 0);
                    
                    if (data.features && data.features.length > 0) {
                        console.log('First feature:', data.features[0]);
                    }
                } catch (error) {
                    console.error('API test failed:', error);
                }
                
                this.loadProjectRoutes(this.currentProject.id);
            } else {
                alert('Please select a project first');
            }
        });

        // Form handlers
        this.setupFormHandlers();
    }

    setupFormHandlers() {
        const projectName = document.getElementById('project-name');
        const developmentYear = document.getElementById('development-year');
        const rowType = document.getElementById('row-type');
        const provinceElement = document.getElementById('province');
        const pipelineDiameter = document.getElementById('pipeline-diameter');
        const customDiameter = document.getElementById('custom-diameter');
        const customDiameterGroup = document.getElementById('custom-diameter-group');
        const pipelineUsage = document.getElementById('pipeline-usage');
        const pipelineUsageGroup = document.getElementById('pipeline-usage-group');
        const multilinePipelinesGroup = document.getElementById('multiline-pipelines-group');
        
        // Debug: Check if all elements are found
        console.log('Form elements check:', {
            projectName: !!projectName,
            rowType: !!rowType,
            pipelineDiameter: !!pipelineDiameter,
            pipelineUsage: !!pipelineUsage,
            pipelineUsageGroup: !!pipelineUsageGroup,
            multilinePipelinesGroup: !!multilinePipelinesGroup
        });

        // Add save project button
        this.addSaveProjectButton();

        projectName.addEventListener('change', () => {
            this.updateProjectInfo();
        });

        developmentYear.addEventListener('change', () => {
            this.updateProjectInfo();
        });

        // Handle ROW type selection for multi-line pipelines
        if (rowType) {
            // Add event listener for dropdown changes
            rowType.addEventListener('change', (e) => {
                console.log('ROW Type changed to:', e.target.value);
                this.handleRowTypeChange(e.target.value);
            });
            
            // Add input event listener as backup
            rowType.addEventListener('input', (e) => {
                console.log('ROW Type input to:', e.target.value);
                this.handleRowTypeChange(e.target.value);
            });
            
            // Also trigger on page load if multi is already selected
            setTimeout(() => {
                if (rowType.value === 'multi') {
                    console.log('Multi-line already selected on page load');
                    this.handleRowTypeChange('multi');
                }
            }, 100);
        }

        province.addEventListener('change', () => {
            this.updateProjectInfo();
        });

        // Handle pipeline diameter selection
        pipelineDiameter.addEventListener('change', () => {
            if (pipelineDiameter.value === 'custom') {
                customDiameterGroup.style.display = 'block';
            } else {
                customDiameterGroup.style.display = 'none';
                customDiameter.value = '';
            }
            this.updateProjectInfo();
        });

        customDiameter.addEventListener('change', () => {
            this.updateProjectInfo();
        });
        
        // Handle pipeline usage selection
        pipelineUsage.addEventListener('change', () => {
            this.updateProjectInfo();
        });
        
        // Add pipeline button handler
        const addPipelineBtn = document.getElementById('add-pipeline-btn');
        addPipelineBtn.addEventListener('click', () => {
            this.addPipelineEntry();
        });
        
        // Add option benefits field handler (now in modal)
        const optionBenefits = document.getElementById('option-benefits');
        if (optionBenefits) {
            optionBenefits.addEventListener('change', () => {
                this.updateProjectInfo();
            });
        }
        
        // Save option button handler (now in modal)
        const saveOptionBtn = document.getElementById('save-option-btn');
        if (saveOptionBtn) {
            saveOptionBtn.addEventListener('click', () => {
                this.saveRouteOption();
            });
        }
        
        // Cancel option button handler (now in modal)
        const cancelOptionBtn = document.getElementById('cancel-option-btn');
        if (cancelOptionBtn) {
            cancelOptionBtn.addEventListener('click', () => {
                this.cancelAddOption();
            });
        }

        // Add province field handler
        const provinceField = document.getElementById('province');
        if (provinceField) {
            provinceField.addEventListener('change', () => {
                this.updateProjectInfo();
            });
        }
        
        // Add status field handler
        const statusField = document.getElementById('status');
        if (statusField) {
            statusField.addEventListener('change', () => {
                this.updateProjectInfo();
            });
        }
        
        // Add ROW Width field handler
        const rowWidth = document.getElementById('row-width');
        rowWidth.addEventListener('change', () => {
            this.updateProjectInfo();
        });
        
        // Add Flow Direction field handler
        const flowDirection = document.getElementById('flow-direction');
        flowDirection.addEventListener('change', () => {
            this.updateProjectInfo();
        });
        
        // Add option number field handler (now in modal)
        const optionNo = document.getElementById('option-no');
        if (optionNo) {
            optionNo.addEventListener('change', () => {
                this.updateProjectInfo();
            });
        }
        
        // Add project selector handler
        const projectSelector = document.getElementById('project-selector');
        projectSelector.addEventListener('change', (e) => {
            this.handleProjectSelection(e.target.value);
        });

        // Add refresh projects button handler
        const refreshProjectsBtn = document.getElementById('refresh-projects-btn');
        if (refreshProjectsBtn) {
            refreshProjectsBtn.addEventListener('click', () => {
                console.log('Manual refresh of projects requested');
                this.loadExistingProjects();
            });
        }

        // Add test API button handler
        const testApiBtn = document.getElementById('test-api-btn');
        if (testApiBtn) {
            testApiBtn.addEventListener('click', async () => {
                console.log('🧪 Testing API directly...');
                try {
                    const response = await fetch('http://localhost:5001/api/projects');
                    console.log('Direct API test - Status:', response.status);
                    const data = await response.json();
                    console.log('Direct API test - Data:', data);
                    alert(`API Test Result: Found ${data.length} projects\nCheck console for details`);
                } catch (error) {
                    console.error('Direct API test failed:', error);
                    alert('API Test Failed: ' + error.message);
                }
            });
        }

        // Add Simple Analytics button handler
        const simpleAnalyticsBtn = document.getElementById('simple-analytics-btn');
        if (simpleAnalyticsBtn) {
            simpleAnalyticsBtn.addEventListener('click', () => {
                this.openSimpleAnalytics();
            });
        }

        // Add Genesis LLM Analysis button handler
        const genesisAnalysisBtn = document.getElementById('genesis-analysis-btn');
        if (genesisAnalysisBtn) {
            genesisAnalysisBtn.addEventListener('click', () => {
                this.openGenesisAnalysis();
            });
        }

        // Add New Route Option button handler
        const addNewRouteBtn = document.getElementById('add-new-route-btn');
        if (addNewRouteBtn) {
            addNewRouteBtn.addEventListener('click', () => {
                this.openAddRouteModal();
            });
        }

        // Add modal event handlers
        this.setupModalHandlers();
    }

    changeBaseLayer(layerType) {
        // Remove existing base layer
        const layers = this.map.getLayers();
        layers.removeAt(0);

        let newLayer;
        switch(layerType) {
            case 'satellite':
                newLayer = new ol.layer.Tile({
                    source: new ol.source.XYZ({
                        url: 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
                        attributions: 'Tiles © Esri'
                    })
                });
                break;
            case 'terrain':
                newLayer = new ol.layer.Tile({
                    source: new ol.source.XYZ({
                        url: 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Terrain_Base/MapServer/tile/{z}/{y}/{x}',
                        attributions: 'Tiles © Esri'
                    })
                });
                break;
            case 'street':
                newLayer = new ol.layer.Tile({
                    source: new ol.source.OSM()
                });
                break;
            default:
                newLayer = new ol.layer.Tile({
                    source: new ol.source.OSM()
                });
        }

        layers.insertAt(0, newLayer);
    }

    // REMOVED: Sample routes - will be replaced with PostGIS data loading
    // loadSampleRoutes() method removed to prepare for PostGIS integration

    addRouteToMap(route) {
        // Convert coordinates to OpenLayers format
        const coordinates = route.coordinates.map(coord => 
            ol.proj.fromLonLat(coord)
        );

        // Create line geometry
        const lineGeometry = new ol.geom.LineString(coordinates);

        // Create feature
        const feature = new ol.Feature({
            geometry: lineGeometry,
            routeId: route.id,
            routeName: route.name,
            area: route.area,
            length: route.length
        });

        // Create vector source and layer
        const vectorSource = new ol.source.Vector({
            features: [feature]
        });

        const vectorLayer = new ol.layer.Vector({
            source: vectorSource,
            style: new ol.style.Style({
                stroke: new ol.style.Stroke({
                    color: route.color,
                    width: 4
                })
            })
        });

        // Add layer to map
        this.map.addLayer(vectorLayer);
        this.routeLayers[route.id] = vectorLayer;
        this.currentRoutes.push(route);
    }

    fitMapToRoutes() {
        if (this.currentRoutes.length === 0) return;

        // Calculate extent of all routes
        let extent = ol.extent.createEmpty();
        
        Object.values(this.routeLayers).forEach(layer => {
            const layerExtent = layer.getSource().getExtent();
            extent = ol.extent.extend(extent, layerExtent);
        });

        // Fit map to extent with padding
        this.map.getView().fit(extent, {
            padding: [50, 50, 50, 50],
            duration: 1000
        });
    }

    handleMapClick(evt) {
        // Check if clicked on a route
        const feature = this.map.forEachFeatureAtPixel(evt.pixel, (feature) => {
            return feature;
        });

        if (feature) {
            const routeId = feature.get('routeId');
            const routeName = feature.get('routeName');
            const area = feature.get('area');
            const length = feature.get('length');

            this.selectRoute(routeId, routeName, area, length);
        }
    }

    selectRoute(routeId, routeName, area, length) {
        // Update route details in the form
        document.getElementById('selected-option').textContent = routeName;
        document.getElementById('route-area').textContent = `${area} Ha`;
        document.getElementById('route-length').textContent = `${length} Km`;
        document.getElementById('option-no').value = routeId;

        // Highlight selected route (optional visual feedback)
        this.highlightRoute(routeId);
    }

    highlightRoute(routeId) {
        // Reset all route styles
        Object.keys(this.routeLayers).forEach(id => {
            const route = this.currentRoutes.find(r => r.id === id);
            if (route) {
                this.routeLayers[id].setStyle(new ol.style.Style({
                    stroke: new ol.style.Stroke({
                        color: route.color,
                        width: 4
                    })
                }));
            }
        });

        // Highlight selected route
        if (this.routeLayers[routeId]) {
            const route = this.currentRoutes.find(r => r.id === routeId);
            this.routeLayers[routeId].setStyle(new ol.style.Style({
                stroke: new ol.style.Stroke({
                    color: route.color,
                    width: 6
                })
            }));
        }
    }

    handleKMLUpload(event) {
        const file = event.target.files[0];
        if (!file) return;

        if (!file.name.toLowerCase().endsWith('.kml')) {
            alert('Please select a KML file');
            return;
        }

        // Check if project is saved first
        if (!this.currentProject) {
            if (confirm('You need to save the project first before uploading KML. Save project now?')) {
                this.saveProject().then(() => {
                    this.uploadKMLToAPI(file);
                }).catch(error => {
                    console.error('Error saving project:', error);
                    alert('Please fill in the project name and save the project first.');
                });
            }
            return;
        }

        this.uploadKMLToAPI(file);
    }

    parseKMLData(kmlData, filename) {
        // Parse KML using OpenLayers KML format
        const kmlFormat = new ol.format.KML();
        const features = kmlFormat.readFeatures(kmlData, {
            dataProjection: 'EPSG:4326',
            featureProjection: 'EPSG:3857'
        });

        if (features.length === 0) {
            alert('No features found in KML file');
            return;
        }

        // Clear existing routes
        this.clearRoutes();

        // Add new routes from KML
        features.forEach((feature, index) => {
            const geometry = feature.getGeometry();
            if (geometry instanceof ol.geom.LineString) {
                this.addKMLRoute(feature, index, filename);
            }
        });

        // Fit map to new routes
        this.fitMapToRoutes();

        // Update UI
        this.updateProjectInfo();
        this.updateRouteSummary();
        alert(`Successfully loaded ${features.length} route(s) from ${filename}`);
    }

    addKMLRoute(feature, index, filename) {
        const routeId = `kml_route_${index}`;
        const routeName = feature.get('name') || `Route ${index + 1}`;
        const colors = ['#ff4444', '#4444ff', '#44ff44', '#ffaa00', '#aa44ff'];
        const color = colors[index % colors.length];

        // Calculate length (approximate)
        const geometry = feature.getGeometry();
        const length = ol.sphere.getLength(geometry) / 1000; // Convert to km

        // Create vector layer
        const vectorSource = new ol.source.Vector({
            features: [feature]
        });

        const vectorLayer = new ol.layer.Vector({
            source: vectorSource,
            style: new ol.style.Style({
                stroke: new ol.style.Stroke({
                    color: color,
                    width: 4
                })
            })
        });

        // Add to map
        this.map.addLayer(vectorLayer);
        this.routeLayers[routeId] = vectorLayer;
        
        // Store route info
        const routeInfo = {
            id: routeId,
            name: routeName,
            color: color,
            length: Math.round(length * 100) / 100,
            area: Math.round(length * 0.1 * 100) / 100 // Approximate area
        };
        
        this.currentRoutes.push(routeInfo);

        // Update feature properties
        feature.set('routeId', routeId);
        feature.set('routeName', routeName);
        feature.set('area', routeInfo.area);
        feature.set('length', routeInfo.length);
    }

    clearRoutes() {
        // Remove all route layers
        Object.values(this.routeLayers).forEach(layer => {
            this.map.removeLayer(layer);
        });
        
        this.routeLayers = {};
        this.currentRoutes = [];
        
        // Update legend to show no routes
        this.updateLegend();
        
        // Clear route details (safely)
        const selectedOption = document.getElementById('selected-option');
        const routeArea = document.getElementById('route-area');
        const routeLength = document.getElementById('route-length');
        const optionNo = document.getElementById('option-no');
        
        if (selectedOption) selectedOption.textContent = '-';
        if (routeArea) routeArea.textContent = '-';
        if (routeLength) routeLength.textContent = '-';
        if (optionNo) optionNo.value = '';
    }

    updateProjectInfo() {
        // Get pipeline diameter value (with null checks)
        const pipelineDiameterEl = document.getElementById('pipeline-diameter');
        const customDiameterEl = document.getElementById('custom-diameter');
        
        const pipelineDiameter = pipelineDiameterEl ? pipelineDiameterEl.value : '';
        const customDiameter = customDiameterEl ? customDiameterEl.value : '';
        
        let diameterValue = null;
        let isCustomDiameter = false;
        
        if (pipelineDiameter === 'custom' && customDiameter) {
            diameterValue = parseFloat(customDiameter);
            isCustomDiameter = true;
        } else if (pipelineDiameter && pipelineDiameter !== 'custom') {
            diameterValue = parseFloat(pipelineDiameter);
        }
        
        // Get province name for display (with null checks)
        const provinceEl = document.getElementById('province');
        const provinceCode = provinceEl ? provinceEl.value : '';
        const provinceName = (provinceEl && provinceCode) ? provinceEl.options[provinceEl.selectedIndex].text : '';
        
        // Get ROW Width value (with null checks)
        const rowWidthEl = document.getElementById('row-width');
        const rowWidthValue = rowWidthEl ? rowWidthEl.value : '';
        const proposedRowWidth = rowWidthValue ? parseFloat(rowWidthValue) : 30.0; // Default to 30m
        
        // Get Flow Direction value (with null checks)
        const flowDirectionEl = document.getElementById('flow-direction');
        const flowDirection = flowDirectionEl ? flowDirectionEl.value : '';
        
        // Handle multi-line pipeline data (with null checks)
        const rowTypeEl = document.getElementById('row-type');
        const rowTypeValue = rowTypeEl ? rowTypeEl.value : '';
        let pipelineData = {};
        
        if (rowTypeValue === 'multi') {
            // For multi-line, store pipeline array
            const multilinePipelines = this.getMultilinePipelineData();
            pipelineData = {
                pipeline_diameter: null, // Not used for multi-line
                pipeline_usage: null, // Not used for multi-line
                is_custom_diameter: false,
                multiline_pipelines: multilinePipelines
            };
        } else {
            // For single line, use existing logic (with null checks)
            const pipelineUsageEl = document.getElementById('pipeline-usage');
            const pipelineUsageValue = pipelineUsageEl ? pipelineUsageEl.value : '';
            pipelineData = {
                pipeline_diameter: diameterValue,
                pipeline_usage: pipelineUsageValue || null,
                is_custom_diameter: isCustomDiameter,
                multiline_pipelines: []
            };
        }
        
        // Store current project data (with null checks)
        const projectNameEl = document.getElementById('project-name');
        const developmentYearEl = document.getElementById('development-year');
        const statusEl = document.getElementById('status');
        
        this.currentProjectData = {
            project_name: projectNameEl ? projectNameEl.value : '',
            development_year: (developmentYearEl && developmentYearEl.value) ? parseInt(developmentYearEl.value) : null,
            row_type: rowTypeValue,
            province_territory: provinceCode,
            project_status: statusEl ? statusEl.value : '',
            proposed_row_width_m: proposedRowWidth,
            flow_direction: flowDirection,
            ...pipelineData,
            metadata: {
                province_name: provinceName
                // Note: option_number and option_benefits are now in modal
            }
        };
        
        console.log('Project data updated:', this.currentProjectData);
    }

    handleRowTypeChange(value) {
        const multilinePipelinesGroup = document.getElementById('multiline-pipelines-group');
        const pipelineDiameter = document.getElementById('pipeline-diameter');
        const pipelineUsageGroup = document.getElementById('pipeline-usage-group');
        const customDiameterGroup = document.getElementById('custom-diameter-group');
        
        if (value === 'multi') {
            // Show multi-line section, hide single-line fields
            if (multilinePipelinesGroup) {
                multilinePipelinesGroup.style.display = 'block';
            }
            if (pipelineDiameter && pipelineDiameter.parentElement) {
                pipelineDiameter.parentElement.style.display = 'none';
            }
            if (pipelineUsageGroup) {
                pipelineUsageGroup.style.display = 'none';
            }
            if (customDiameterGroup) {
                customDiameterGroup.style.display = 'none';
            }
            
            // Add first pipeline entry if none exist
            if (document.querySelectorAll('.pipeline-entry').length === 0) {
                this.addPipelineEntry();
            }
        } else {
            // Show single-line fields, hide multi-line section
            if (multilinePipelinesGroup) {
                multilinePipelinesGroup.style.display = 'none';
            }
            if (pipelineDiameter && pipelineDiameter.parentElement) {
                pipelineDiameter.parentElement.style.display = 'block';
            }
            if (pipelineUsageGroup) {
                pipelineUsageGroup.style.display = 'block';
            }
            // Clear all pipeline entries
            this.clearPipelineEntries();
        }
        this.updateProjectInfo();
    }

    // Debug method to manually test multi-line mode
    testMultilineMode() {
        console.log('Testing multi-line mode manually');
        const rowType = document.getElementById('row-type');
        const multilinePipelinesGroup = document.getElementById('multiline-pipelines-group');
        const pipelineDiameter = document.getElementById('pipeline-diameter');
        const pipelineUsageGroup = document.getElementById('pipeline-usage-group');
        
        console.log('Elements found:', {
            rowType: rowType,
            multilinePipelinesGroup: multilinePipelinesGroup,
            pipelineDiameter: pipelineDiameter,
            pipelineUsageGroup: pipelineUsageGroup
        });
        
        // Force multi-line mode
        multilinePipelinesGroup.style.display = 'block';
        pipelineDiameter.parentElement.style.display = 'none';
        pipelineUsageGroup.style.display = 'none';
        
        // Add a pipeline entry
        this.addPipelineEntry();
    }

    // =============================================================================
    // MULTI-LINE PIPELINE METHODS
    // =============================================================================
    
    addPipelineEntry() {
        // Add a new pipeline entry to the multi-line list
        const pipelineList = document.getElementById('pipeline-list');
        const entryCount = document.querySelectorAll('.pipeline-entry').length;
        
        const entryDiv = document.createElement('div');
        entryDiv.className = 'pipeline-entry';
        entryDiv.innerHTML = `
            <select class="pipeline-diameter">
                <option value="">Select diameter</option>
                <option value="8">8 inches</option>
                <option value="12">12 inches</option>
                <option value="16">16 inches</option>
                <option value="20">20 inches</option>
                <option value="24">24 inches</option>
                <option value="30">30 inches</option>
                <option value="36">36 inches</option>
                <option value="42">42 inches</option>
                <option value="48">48 inches</option>
            </select>
            <span class="multiply-symbol">×</span>
            <input type="number" class="pipeline-quantity" min="1" max="10" value="1" placeholder="Qty">
            <select class="pipeline-usage">
                <option value="">Usage</option>
                <option value="oil">Oil</option>
                <option value="condensate">Condensate</option>
                <option value="sweet_gas">Sweet Gas</option>
                <option value="sour_gas">Sour Gas</option>
                <option value="co2">CO2</option>
                <option value="hydrogen">Hydrogen</option>
                <option value="fresh_water">Fresh Water</option>
                <option value="produced_water">Produced Water</option>
            </select>
            <button type="button" class="remove-pipeline">Remove</button>
        `;
        
        pipelineList.appendChild(entryDiv);
        
        // Add event listeners for the new entry
        const diameterSelect = entryDiv.querySelector('.pipeline-diameter');
        const quantityInput = entryDiv.querySelector('.pipeline-quantity');
        const usageSelect = entryDiv.querySelector('.pipeline-usage');
        const removeBtn = entryDiv.querySelector('.remove-pipeline');
        
        diameterSelect.addEventListener('change', () => {
            this.updateProjectInfo();
        });
        
        quantityInput.addEventListener('change', () => {
            this.updateProjectInfo();
        });
        
        usageSelect.addEventListener('change', () => {
            this.updateProjectInfo();
        });
        
        removeBtn.addEventListener('click', () => {
            this.removePipelineEntry(entryDiv);
        });
        
        this.updateProjectInfo();
    }
    
    removePipelineEntry(entryDiv) {
        // Remove a pipeline entry
        entryDiv.remove();
        
        // If no entries left, add one back
        if (document.querySelectorAll('.pipeline-entry').length === 0) {
            this.addPipelineEntry();
        }
        
        this.updateProjectInfo();
    }
    
    clearPipelineEntries() {
        // Clear all pipeline entries
        const pipelineList = document.getElementById('pipeline-list');
        pipelineList.innerHTML = '';
    }
    
    getMultilinePipelineData() {
        // Collect multi-line pipeline data
        const entries = document.querySelectorAll('.pipeline-entry');
        const pipelines = [];
        
        entries.forEach(entry => {
            const diameter = entry.querySelector('.pipeline-diameter').value;
            const quantity = entry.querySelector('.pipeline-quantity').value;
            const usage = entry.querySelector('.pipeline-usage').value;
            
            if (diameter && quantity) {
                pipelines.push({
                    diameter: parseFloat(diameter),
                    quantity: parseInt(quantity),
                    usage: usage || null
                });
            }
        });
        
        return pipelines;
    }
    
    populateMultilinePipelines(pipelinesData) {
        console.log('populateMultilinePipelines called with:', pipelinesData);
        
        // Clear existing entries first
        this.clearPipelineEntries();
        
        // Add entries for each saved pipeline
        pipelinesData.forEach((pipelineData, index) => {
            console.log(`Adding pipeline entry ${index + 1}:`, pipelineData);
            this.addPipelineEntry();
            
            // Get the last added entry
            const entries = document.querySelectorAll('.pipeline-entry');
            const lastEntry = entries[entries.length - 1];
            console.log('Last entry element:', lastEntry);
            
            // Populate the entry with saved data
            if (lastEntry) {
                const diameterSelect = lastEntry.querySelector('.pipeline-diameter');
                const quantityInput = lastEntry.querySelector('.pipeline-quantity');
                const usageSelect = lastEntry.querySelector('.pipeline-usage');
                
                console.log('Found elements:', {
                    diameterSelect: !!diameterSelect,
                    quantityInput: !!quantityInput,
                    usageSelect: !!usageSelect
                });
                
                if (diameterSelect) {
                    diameterSelect.value = pipelineData.diameter || '';
                    console.log('Set diameter to:', pipelineData.diameter);
                }
                if (quantityInput) {
                    quantityInput.value = pipelineData.quantity || 1;
                    console.log('Set quantity to:', pipelineData.quantity);
                }
                if (usageSelect) {
                    usageSelect.value = pipelineData.usage || '';
                    console.log('Set usage to:', pipelineData.usage);
                }
            }
        });
        
        console.log(`Populated ${pipelinesData.length} pipeline entries`);
    }

    // =============================================================================
    // API HEALTH CHECK METHODS
    // =============================================================================
    
    async checkAPIHealth() {
        console.log('🔍 Checking API server health...');
        
        try {
            const response = await fetch(`${this.apiBaseUrl}/health`, {
                method: 'GET',
                timeout: 5000
            });
            
            if (response.ok) {
                const result = await response.json();
                console.log('✅ API server is healthy:', result);
            } else {
                console.error('❌ API server responded with error:', response.status);
            }
        } catch (error) {
            console.error('❌ Cannot connect to API server:', error.message);
            console.error('🔧 Make sure the API server is running on port 5001');
            console.error('💡 Try running: python pipeline_project_api.py');
        }
    }

    // =============================================================================
    // PROJECT MANAGEMENT METHODS
    // =============================================================================
    
    async loadExistingProjects() {
        // Load existing projects into the dropdown selector
        console.log('Loading existing projects from API...');
        
        try {
            console.log(`Fetching from: ${this.apiBaseUrl}/projects`);
            console.log('Full URL being called:', `${this.apiBaseUrl}/projects`);
            
            const response = await fetch(`${this.apiBaseUrl}/projects`);
            
            console.log('API Response status:', response.status);
            console.log('API Response headers:', response.headers);
            
            if (!response.ok) {
                console.error(`API Error: ${response.status} - ${response.statusText}`);
                const errorText = await response.text();
                console.error('Error response body:', errorText);
                this.showProjectLoadError(`API Error: ${response.status} - ${response.statusText}`);
                return;
            }
            
            const result = await response.json();
            console.log('API Response data:', result);
            console.log('API Response type:', typeof result);
            console.log('Is array?', Array.isArray(result));
            
            if (result && Array.isArray(result)) {
                const selector = document.getElementById('project-selector');
                
                // Clear existing options and rebuild
                selector.innerHTML = '';
                
                // Always add "Create New Project" option first
                const createNewOption = document.createElement('option');
                createNewOption.value = '';
                createNewOption.textContent = '-- Create New Project --';
                selector.appendChild(createNewOption);
                
                if (result.length === 0) {
                    console.log('No existing projects found in database');
                } else {
                    // Add separator
                    const separatorOption = document.createElement('option');
                    separatorOption.value = '';
                    separatorOption.textContent = '--- Existing Projects ---';
                    separatorOption.disabled = true;
                    selector.appendChild(separatorOption);
                    
                    // Add existing projects
                    result.forEach(project => {
                        const option = document.createElement('option');
                        option.value = project.id;
                        option.textContent = `${project.project_name} (${project.development_year || 'No year'})`;
                        selector.appendChild(option);
                    });
                    
                    console.log(`✅ Successfully loaded ${result.length} existing projects`);
                }
            } else {
                console.error('Invalid API response format:', result);
                this.showProjectLoadError('Invalid API response format');
            }
        } catch (error) {
            console.error('❌ Error loading existing projects:', error);
            this.showProjectLoadError(error.message);
        }
        console.error('2. Check if PostgreSQL database is running');
        console.error('3. Check the .env file for correct database credentials');
        console.error('4. Check browser network tab for failed requests');
    }
    
    async handleProjectSelection(projectId) {
        // Handle selection of an existing project
        if (!projectId) {
            // Creating new project - clear form
            this.clearForm();
            this.currentProject = null;
            this.updateSaveButton(false);
            return;
        }
        
        try {
            // Load project details
            const response = await fetch(`${this.apiBaseUrl}/projects/${projectId}`);
            if (!response.ok) {
                throw new Error(`Failed to load project: ${response.statusText}`);
            }
            
            const result = await response.json();
            if (result) {
                console.log('Loading project data:', result);
                console.log('Multiline pipelines:', result.multiline_pipelines);
                this.populateForm(result);
                this.currentProject = result;
                this.updateSaveButton(true);
                
                // Load routes for this project
                await this.loadProjectRoutes(projectId);
                
                // Load route options for display
                await this.loadProjectRouteOptions();
            }
        } catch (error) {
            console.error('Error loading project:', error);
            alert('Error loading project: ' + error.message);
        }
    }
    
    populateForm(project) {
        // Populate form fields with project data (with null checks)
        const setFieldValue = (id, value) => {
            const element = document.getElementById(id);
            if (element) {
                element.value = value || '';
            }
        };
        
        // Parse metadata if it exists
        let metadata = {};
        if (project.metadata) {
            try {
                metadata = typeof project.metadata === 'string' ? JSON.parse(project.metadata) : project.metadata;
            } catch (e) {
                console.warn('Error parsing project metadata:', e);
                metadata = {};
            }
        }
        
        setFieldValue('project-name', project.project_name);
        setFieldValue('development-year', project.development_year);
        setFieldValue('row-type', project.row_type);
        setFieldValue('province', project.province_territory);
        setFieldValue('status', metadata.project_status || project.project_status);
        setFieldValue('pipeline-diameter', metadata.pipeline_diameter || project.pipeline_diameter);
        setFieldValue('pipeline-usage', metadata.pipeline_usage || project.pipeline_usage);
        setFieldValue('row-width', metadata.proposed_row_width_m || project.proposed_row_width_m || 30);
        setFieldValue('flow-direction', metadata.flow_direction || project.flow_direction);
        
        // Note: option-no and option-benefits are now in the modal, not in main form

        // Handle custom diameter
        const isCustomDiameter = metadata.is_custom_diameter || project.is_custom_diameter;
        const diameterValue = metadata.pipeline_diameter || project.pipeline_diameter;
        
        if (isCustomDiameter && diameterValue) {
            const pipelineDiameterEl = document.getElementById('pipeline-diameter');
            const customDiameterEl = document.getElementById('custom-diameter');
            const customDiameterGroupEl = document.getElementById('custom-diameter-group');
            
            if (pipelineDiameterEl) pipelineDiameterEl.value = 'custom';
            if (customDiameterEl) customDiameterEl.value = diameterValue;
            if (customDiameterGroupEl) customDiameterGroupEl.style.display = 'block';
        }
        
        // Handle ROW type change after populating form
        const rowType = project.row_type || '';
        console.log('Populating form with ROW type:', rowType);
        this.handleRowTypeChange(rowType);
        
        // If multi-line, populate the pipeline entries
        if (rowType === 'multi' && project.multiline_pipelines && project.multiline_pipelines.length > 0) {
            console.log('Loading multi-line pipelines:', project.multiline_pipelines);
            this.populateMultilinePipelines(project.multiline_pipelines);
        }
        
        // Load existing route options for this project
        this.loadExistingRouteOptions(project.id);
        
        // Update project info
        this.updateProjectInfo();
    }
    
    updateSaveButton(isEditing) {
        // Update save button text based on mode
        const saveBtn = document.getElementById('save-project-btn') || 
                       document.querySelector('button[onclick*="saveProject"]') || 
                       document.querySelector('.form-input[style*="background-color: #2c5aa0"]');
        if (saveBtn) {
            saveBtn.textContent = isEditing ? 'Update Project' : 'Save Project';
        } else {
            console.log('Save button not found - this is normal if it hasn\'t been created yet');
        }
    }
    
    async loadProjectRoutes(projectId) {
        // Load and display routes for the selected project
        try {
            const response = await fetch(`${this.apiBaseUrl}/projects/${projectId}/routes/geojson`);
            if (!response.ok) return;
            
            const geojsonData = await response.json();
            if (geojsonData && geojsonData.features && geojsonData.features.length > 0) {
                console.log('Loading routes to map:', geojsonData.features.length, 'features');
                this.clearRoutes();
                this.addGeoJSONToMap(geojsonData);
                this.fitMapToRoutes();
            } else {
                console.log('No routes found for project', projectId);
            }
        } catch (error) {
            console.warn('Error loading project routes:', error);
        }
    }

    // =============================================================================
    // MAP UTILITY METHODS
    // =============================================================================
    
    refreshMap() {
        // Force map to recalculate its size and refresh
        if (this.map) {
            const mapContainer = document.getElementById('map');
            console.log('Manual refresh - Container dimensions:', mapContainer.offsetWidth, 'x', mapContainer.offsetHeight);
            
            this.map.updateSize();
            this.map.render();
            
            // Force a complete re-render
            setTimeout(() => {
                this.map.updateSize();
                this.map.render();
                console.log('Map refreshed manually - complete');
            }, 100);
        } else {
            console.warn('Cannot refresh map - map not initialized');
        }
    }

    clearAllRoutes() {
        // Clear all route layers from the map
        if (this.map) {
            const layers = this.map.getLayers();
            const layersToRemove = [];
            
            layers.forEach(layer => {
                // Keep base layers, remove route layers
                if (layer.get('name') && layer.get('name').includes('route')) {
                    layersToRemove.push(layer);
                }
            });
            
            layersToRemove.forEach(layer => {
                this.map.removeLayer(layer);
            });
            
            // Clear route tracking
            this.routeLayers = {};
            this.currentRoutes = [];
            
            console.log('Cleared all routes from map');
        }
    }
    
    updateRouteSummary() {
        // Update the route summary panel
        const routeSummary = document.getElementById('route-summary');
        const selectedOption = document.getElementById('selected-option');
        const routeLength = document.getElementById('route-length');
        const routeArea = document.getElementById('route-area');
        
        if (this.currentRoutes.length > 0) {
            // Show the summary panel
            routeSummary.style.display = 'block';
            
            // Calculate totals
            let totalLength = 0;
            let totalArea = 0;
            const optionNames = [];
            
            this.currentRoutes.forEach(route => {
                totalLength += route.length || 0;
                if (route.name) optionNames.push(route.name);
            });
            
            // Calculate area based on ROW width and total length
            const rowWidth = parseFloat(document.getElementById('row-width').value) || 30;
            totalArea = (totalLength * rowWidth) / 10000; // Convert to hectares
            
            // Update display
            selectedOption.textContent = optionNames.length > 0 ? optionNames.join(', ') : `${this.currentRoutes.length} route(s)`;
            routeLength.textContent = `${totalLength.toFixed(2)} km`;
            routeArea.textContent = `${totalArea.toFixed(2)} ha`;
        } else {
            // Hide the summary panel
            routeSummary.style.display = 'none';
        }
    }
    
    async saveRouteOption() {
        // Save the current route option
        if (!this.currentProject) {
            alert('Please save the project first before adding route options.');
            return;
        }
        
        const optionDescription = document.getElementById('option-no').value.trim();
        const optionBenefits = document.getElementById('option-benefits').value.trim();
        const kmlFile = document.getElementById('upload-kml').files[0];
        const isEditing = this.editingRouteId !== null;
        
        if (!optionDescription) {
            alert('Please enter an option description.');
            return;
        }
        
        if (!kmlFile && !isEditing) {
            alert('Please upload a KML file for this route option.');
            return;
        }
        
        try {
            if (isEditing) {
                // Update existing route
                if (kmlFile) {
                    // If new KML file provided, delete old route and create new one
                    await fetch(`${this.apiBaseUrl}/routes/${this.editingRouteId}`, {
                        method: 'DELETE'
                    });
                    await this.uploadKMLToAPI(kmlFile);
                } else {
                    // Just update metadata
                    const response = await fetch(`${this.apiBaseUrl}/routes/${this.editingRouteId}`, {
                        method: 'PUT',
                        headers: {
                            'Content-Type': 'application/json'
                        },
                        body: JSON.stringify({
                            route_name: optionDescription,
                            route_description: optionBenefits
                        })
                    });
                    
                    if (!response.ok) {
                        const errorData = await response.json();
                        throw new Error(errorData.error || 'Failed to update route');
                    }
                }
                
                alert('Route option updated successfully!');
            } else {
                // Create new route
                await this.uploadKMLToAPI(kmlFile);
                alert('Route option saved successfully!');
            }
            
            // Clear the form
            this.clearOptionForm();
            
            // Reload the options list and map
            await this.loadProjectRouteOptions();
            await this.loadProjectRoutes(this.currentProject.id);
            
        } catch (error) {
            console.error('Error saving route option:', error);
            alert('Error saving route option: ' + error.message);
        }
    }
    
    clearOptionForm() {
        // Clear the add option form
        document.getElementById('option-no').value = '';
        document.getElementById('option-benefits').value = '';
        document.getElementById('upload-kml').value = '';
        
        // Reset edit mode
        this.editingRouteId = null;
        
        // Reset button text
        const saveBtn = document.getElementById('save-option-btn');
        if (saveBtn) {
            saveBtn.textContent = 'Save Route Option';
        }
        
        // Hide cancel button
        const cancelBtn = document.getElementById('cancel-option-btn');
        if (cancelBtn) {
            cancelBtn.style.display = 'none';
        }
    }
    
    cancelAddOption() {
        // Cancel adding new option
        this.clearOptionForm();
    }
    
    async loadProjectRouteOptions() {
        // Load and display existing route options for the current project
        if (!this.currentProject) return;
        
        try {
            const response = await fetch(`${this.apiBaseUrl}/projects/${this.currentProject.id}/routes/geojson`);
            if (!response.ok) {
                console.warn('Could not load route options');
                return;
            }
            
            const geojsonData = await response.json();
            this.displayRouteOptions(geojsonData.features || []);
            
            // Update route summary
            this.updateRouteSummaryDisplay(geojsonData.features || []);
            
        } catch (error) {
            console.error('Error loading route options:', error);
        }
    }
    
    displayRouteOptions(routeFeatures) {
        const optionsList = document.getElementById('options-list');
        const noOptionsMessage = document.getElementById('no-options-message');
        
        if (routeFeatures.length === 0) {
            if (noOptionsMessage) {
                noOptionsMessage.style.display = 'block';
            }
            return;
        }
        
        // Hide no options message
        if (noOptionsMessage) {
            noOptionsMessage.style.display = 'none';
        }
        
        // Clear existing options (except no-options message)
        const existingOptions = optionsList.querySelectorAll('.option-item');
        existingOptions.forEach(item => item.remove());
        
        // Add each route option
        routeFeatures.forEach((feature, index) => {
            const properties = feature.properties || {};
            console.log('Displaying route option:', properties);
            
            const optionName = properties.route_name || `Option ${index + 1}`;
            const lengthKm = properties.length_km || 0;
            const length = lengthKm ? `${lengthKm.toFixed(2)} km` : 'Length unknown';
            const benefits = properties.route_description || 'No benefits described';
            
            // Calculate area: length (km) × ROW width (m) = area in square meters, then convert to hectares
            const rowWidthM = this.getProjectRowWidth(); // Get ROW width from current project
            const lengthM = lengthKm * 1000; // Convert km to meters
            const areaSqM = lengthM * rowWidthM; // Area in square meters
            const areaHa = areaSqM / 10000; // Convert to hectares (1 hectare = 10,000 sq meters)
            const areaText = areaHa > 0 ? `${areaHa.toFixed(2)} ha` : 'Area unknown';
            
            console.log('Area calculation:', {
                lengthKm: lengthKm,
                lengthM: lengthM,
                rowWidthM: rowWidthM,
                areaSqM: areaSqM,
                areaHa: areaHa
            });
            
            const optionDiv = document.createElement('div');
            optionDiv.className = 'option-item';
            
            // Create elements safely to avoid XSS issues
            optionDiv.innerHTML = `
                <div class="option-header">
                    <div class="option-title"></div>
                </div>
                <div class="option-details">
                    <div class="route-metrics">
                        <div class="metric-item">
                            <div class="metric-label">Length:</div>
                            <div class="metric-value length-text"></div>
                        </div>
                        <div class="metric-item">
                            <div class="metric-label">Area:</div>
                            <div class="metric-value area-text"></div>
                        </div>
                        <div class="metric-actions">
                            <button class="option-btn-small edit-btn" data-route-id="${properties.id}">Edit</button>
                            <button class="option-btn-small remove-btn" data-route-id="${properties.id}">Remove</button>
                        </div>
                    </div>
                    <div class="option-benefits-text"></div>
                </div>
            `;
            
            // Set text content safely
            optionDiv.querySelector('.option-title').textContent = optionName;
            optionDiv.querySelector('.length-text').textContent = length;
            optionDiv.querySelector('.area-text').textContent = areaText;
            optionDiv.querySelector('.option-benefits-text').textContent = benefits;
            
            // Add event listeners to the buttons
            const editBtn = optionDiv.querySelector('.edit-btn');
            const removeBtn = optionDiv.querySelector('.remove-btn');
            
            console.log('Adding event listeners for route ID:', properties.id);
            
            editBtn.addEventListener('click', (e) => {
                e.preventDefault();
                console.log('Edit button clicked for route ID:', properties.id);
                this.editRouteOption(properties.id);
            });
            
            removeBtn.addEventListener('click', (e) => {
                e.preventDefault();
                console.log('Remove button clicked for route ID:', properties.id);
                this.removeRouteOption(properties.id);
            });
            
            optionsList.appendChild(optionDiv);
        });
    }
    
    updateRouteSummaryDisplay(routeFeatures) {
        const routeSummary = document.getElementById('route-summary');
        const totalOptions = document.getElementById('total-options');
        const totalLength = document.getElementById('total-length');
        const totalArea = document.getElementById('total-area');
        
        if (routeFeatures.length > 0) {
            routeSummary.style.display = 'block';
            
            const totalLengthKm = routeFeatures.reduce((sum, feature) => {
                return sum + (feature.properties.length_km || 0);
            }, 0);
            
            // Calculate total area using ROW width
            const rowWidthM = this.getProjectRowWidth();
            const totalLengthM = totalLengthKm * 1000; // Convert to meters
            const totalAreaSqM = totalLengthM * rowWidthM; // Area in square meters
            const totalAreaHa = totalAreaSqM / 10000; // Convert to hectares
            
            totalOptions.textContent = routeFeatures.length;
            totalLength.textContent = `${totalLengthKm.toFixed(2)} km`;
            totalArea.textContent = `${totalAreaHa.toFixed(2)} ha`;
            
            console.log('Route summary totals:', {
                totalLengthKm: totalLengthKm,
                rowWidthM: rowWidthM,
                totalAreaHa: totalAreaHa
            });
        } else {
            routeSummary.style.display = 'none';
        }
    }
    
    async editRouteOption(routeId) {
        // Edit route option - populate form with existing data
        if (!this.currentProject) {
            alert('No project selected');
            return;
        }
        
        console.log('Editing route option with ID:', routeId);
        
        try {
            // Get route data from API
            const response = await fetch(`${this.apiBaseUrl}/projects/${this.currentProject.id}/routes/geojson`);
            if (!response.ok) {
                throw new Error('Failed to load route data');
            }
            
            const geojsonData = await response.json();
            const routeFeature = geojsonData.features.find(f => f.properties.id == routeId);
            
            if (!routeFeature) {
                alert('Route data not found');
                return;
            }
            
            const properties = routeFeature.properties;
            
            // Populate the form with existing data
            document.getElementById('option-no').value = properties.route_name || '';
            document.getElementById('option-benefits').value = properties.route_description || '';
            
            // Clear the file input (user needs to re-upload if they want to change geometry)
            document.getElementById('upload-kml').value = '';
            
            // Store the route ID being edited
            this.editingRouteId = routeId;
            
            // Update the save button text
            const saveBtn = document.getElementById('save-option-btn');
            if (saveBtn) {
                saveBtn.textContent = 'Update Route Option';
            }
            
            // Show cancel button
            const cancelBtn = document.getElementById('cancel-option-btn');
            if (cancelBtn) {
                cancelBtn.style.display = 'inline-block';
            }
            
            // Scroll to the form
            document.getElementById('add-option-section').scrollIntoView({ behavior: 'smooth' });
            
            alert('Route loaded for editing. Update the description and benefits as needed. KML file upload is optional - leave blank to keep existing route geometry.');
            
        } catch (error) {
            console.error('Error loading route for editing:', error);
            alert('Error loading route data: ' + error.message);
        }
    }
    
    async removeRouteOption(routeId) {
        // Remove a route option
        const confirmed = confirm('Are you sure you want to remove this route option? This action cannot be undone.');
        
        if (confirmed) {
            try {
                const response = await fetch(`${this.apiBaseUrl}/routes/${routeId}`, {
                    method: 'DELETE'
                });
                
                if (response.ok) {
                    const result = await response.json();
                    alert('Route option removed successfully!');
                    
                    // Refresh the display
                    await this.loadProjectRouteOptions();
                    await this.loadProjectRoutes(this.currentProject.id);
                } else {
                    const errorData = await response.json();
                    throw new Error(errorData.error || 'Failed to remove route option');
                }
            } catch (error) {
                console.error('Error removing route option:', error);
                alert('Error removing route option: ' + error.message);
            }
        }
    }
    
    addAnotherOption() {
        // This method is now replaced by the new save/cancel system
        this.clearOptionForm();
        
        // Show success message
        alert('Ready to add a new route option. Please enter the option description, benefits, and upload the KML file.');
    }
    
    async loadExistingRouteOptions(projectId) {
        // Load existing route options from the database
        try {
            const response = await fetch(`${this.apiBaseUrl}/projects/${projectId}/routes/geojson`);
            if (!response.ok) {
                console.warn('Could not load existing route options');
                return;
            }
            
            const result = await response.json();
            if (result.success && result.data && result.data.features) {
                this.displayExistingOptions(result.data.features);
            }
        } catch (error) {
            console.error('Error loading existing route options:', error);
        }
    }
    
    displayExistingOptions(routeFeatures) {
        const existingOptionsDiv = document.getElementById('existing-options');
        const optionsList = document.getElementById('options-list');
        
        if (routeFeatures.length === 0) {
            existingOptionsDiv.style.display = 'none';
            return;
        }
        
        // Show the existing options section
        existingOptionsDiv.style.display = 'block';
        
        // Clear existing list
        optionsList.innerHTML = '';
        
        // Add each route option
        routeFeatures.forEach((feature, index) => {
            const properties = feature.properties || {};
            const optionName = properties.route_name || properties.name || `Option ${index + 1}`;
            const length = properties.length_km ? `${properties.length_km.toFixed(2)} km` : 'Length unknown';
            const description = properties.route_description || 'No description';
            
            const optionDiv = document.createElement('div');
            optionDiv.className = 'option-item';
            optionDiv.innerHTML = `
                <div class="option-info">
                    <div class="option-name">${optionName}</div>
                    <div class="option-details">${length} • ${description}</div>
                </div>
                <div class="option-actions">
                    <button class="option-action-btn edit-option" onclick="window.pipelineApp.editRouteOption(${index})">Edit</button>
                    <button class="option-action-btn remove-option" onclick="window.pipelineApp.removeRouteOption(${index})">Remove</button>
                </div>
            `;
            
            optionsList.appendChild(optionDiv);
        });
    }
    
    // Duplicate functions removed - using the proper implementations above

    // =============================================================================
    // MODAL AND ANALYTICS METHODS
    // =============================================================================
    
    setupModalHandlers() {
        // Analytics Modal handlers
        const analyticsModal = document.getElementById('analytics-modal');
        const closeAnalyticsBtn = document.getElementById('close-analytics-modal');
        const closeAnalyticsFooterBtn = document.getElementById('close-analytics-btn');
        const exportBtn = document.getElementById('export-analytics-btn');
        
        closeAnalyticsBtn.addEventListener('click', () => {
            this.closeAnalyticsModal();
        });
        
        closeAnalyticsFooterBtn.addEventListener('click', () => {
            this.closeAnalyticsModal();
        });
        
        analyticsModal.addEventListener('click', (e) => {
            if (e.target === analyticsModal) {
                this.closeAnalyticsModal();
            }
        });
        
        exportBtn.addEventListener('click', () => {
            this.exportAnalyticsData();
        });
        
        // Add Route Modal handlers
        const addRouteModal = document.getElementById('add-route-modal');
        const closeAddRouteBtn = document.getElementById('close-add-route-modal');
        const cancelAddRouteBtn = document.getElementById('cancel-add-route-btn');
        const saveRouteModalBtn = document.getElementById('save-route-modal-btn');
        
        closeAddRouteBtn.addEventListener('click', () => {
            this.closeAddRouteModal();
        });
        
        cancelAddRouteBtn.addEventListener('click', () => {
            this.closeAddRouteModal();
        });
        
        addRouteModal.addEventListener('click', (e) => {
            if (e.target === addRouteModal) {
                this.closeAddRouteModal();
            }
        });
        
        saveRouteModalBtn.addEventListener('click', () => {
            this.saveRouteFromModal();
        });
        
        // Close modals with Escape key
        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape') {
                if (analyticsModal.style.display === 'block') {
                    this.closeAnalyticsModal();
                }
                if (addRouteModal.style.display === 'block') {
                    this.closeAddRouteModal();
                }
            }
        });
    }
    
    async openSimpleAnalytics() {
        if (!this.currentProject) {
            alert('Please select or create a project first.');
            return;
        }
        
        const modal = document.getElementById('analytics-modal');
        const content = document.getElementById('analytics-content');
        
        // Show modal
        modal.style.display = 'block';
        content.innerHTML = '<p>Loading analytics...</p>';
        
        try {
            // Get route data
            const response = await fetch(`${this.apiBaseUrl}/projects/${this.currentProject.id}/routes/geojson`);
            if (!response.ok) {
                throw new Error('Failed to load route data');
            }
            
            const geojsonData = await response.json();
            const routes = geojsonData.features || [];
            
            if (routes.length === 0) {
                content.innerHTML = `
                    <div class="analytics-summary">
                        <h4>No Route Options Available</h4>
                        <p>Please add route options to see analytics.</p>
                    </div>
                `;
                return;
            }
            
            // Generate analytics content
            const analyticsHTML = this.generateAnalyticsHTML(routes);
            content.innerHTML = analyticsHTML;
            
        } catch (error) {
            console.error('Error loading analytics:', error);
            content.innerHTML = `
                <div class="analytics-summary" style="background-color: #ffe6e6; border-color: #ff9999;">
                    <h4>Error Loading Analytics</h4>
                    <p>Unable to load route data: ${error.message}</p>
                </div>
            `;
        }
    }
    
    closeAnalyticsModal() {
        const modal = document.getElementById('analytics-modal');
        modal.style.display = 'none';
    }
    
    openGenesisAnalysis() {
        // Open the Genesis LLM Analysis page
        if (!this.currentProject) {
            alert('Please select or create a project first.');
            return;
        }
        
        console.log('Opening Genesis LLM Analysis for project:', this.currentProject.project_name);
        
        // Open the analysis page in a new tab/window
        window.open('Pipeline_Analysis_R1.html', '_blank');
    }
    
    openAddRouteModal() {
        if (!this.currentProject) {
            alert('Please select or create a project first.');
            return;
        }
        
        const modal = document.getElementById('add-route-modal');
        
        // Clear form fields
        document.getElementById('modal-option-no').value = '';
        document.getElementById('modal-upload-kml').value = '';
        document.getElementById('modal-option-benefits').value = '';
        
        // Show modal
        modal.style.display = 'block';
        
        // Focus on first input
        setTimeout(() => {
            document.getElementById('modal-option-no').focus();
        }, 100);
    }
    
    closeAddRouteModal() {
        const modal = document.getElementById('add-route-modal');
        modal.style.display = 'none';
        
        // Clear form fields
        document.getElementById('modal-option-no').value = '';
        document.getElementById('modal-upload-kml').value = '';
        document.getElementById('modal-option-benefits').value = '';
    }
    
    async saveRouteFromModal() {
        const optionDescription = document.getElementById('modal-option-no').value.trim();
        const optionBenefits = document.getElementById('modal-option-benefits').value.trim();
        const kmlFile = document.getElementById('modal-upload-kml').files[0];
        
        if (!optionDescription) {
            alert('Please enter an option description.');
            return;
        }
        
        if (!kmlFile) {
            alert('Please upload a KML file for this route option.');
            return;
        }
        
        try {
            // Create FormData with the modal form data
            const formData = new FormData();
            formData.append('file', kmlFile);
            
            if (optionDescription) {
                formData.append('route_name', optionDescription);
            }
            if (optionBenefits) {
                formData.append('route_description', optionBenefits);
            }
            
            // Upload to API
            const response = await fetch(`${this.apiBaseUrl}/projects/${this.currentProject.id}/upload-kml`, {
                method: 'POST',
                body: formData
            });
            
            const result = await response.json();
            
            if (result.route) {
                console.log('KML uploaded successfully:', result.route);
                alert(`Route option "${optionDescription}" saved successfully! Route length: ${result.route.length_km.toFixed(2)} km`);
                
                // Close modal
                this.closeAddRouteModal();
                
                // Reload routes and options display
                await this.loadProjectRoutes(this.currentProject.id);
                await this.loadProjectRouteOptions();
                
            } else {
                throw new Error(result.error || 'Failed to upload KML');
            }
        } catch (error) {
            console.error('Error saving route option:', error);
            alert('Error saving route option: ' + error.message);
        }
    }
    
    generateAnalyticsHTML(routes) {
        const rowWidth = this.getProjectRowWidth();
        
        // Calculate totals and metrics
        let totalLength = 0;
        let totalArea = 0;
        let shortestRoute = null;
        let longestRoute = null;
        
        const routeMetrics = routes.map(route => {
            const props = route.properties;
            const length = props.length_km || 0;
            const area = (length * 1000 * rowWidth) / 10000; // Convert to hectares
            
            totalLength += length;
            totalArea += area;
            
            if (!shortestRoute || length < shortestRoute.length) {
                shortestRoute = { name: props.route_name, length: length };
            }
            if (!longestRoute || length > longestRoute.length) {
                longestRoute = { name: props.route_name, length: length };
            }
            
            return {
                name: props.route_name || 'Unnamed Route',
                description: props.route_description || 'No description',
                length: length,
                area: area,
                lengthFormatted: `${length.toFixed(2)} km`,
                areaFormatted: `${area.toFixed(2)} ha`
            };
        });
        
        const avgLength = totalLength / routes.length;
        const avgArea = totalArea / routes.length;
        
        return `
            <div class="analytics-summary">
                <h4>Project: ${this.currentProject.project_name || 'Unnamed Project'}</h4>
                <p><strong>ROW Width:</strong> ${rowWidth}m | <strong>Total Routes:</strong> ${routes.length}</p>
            </div>
            
            <div class="metric-grid">
                <div class="metric-card">
                    <div class="metric-value">${totalLength.toFixed(2)}</div>
                    <div class="metric-label">Total Length (km)</div>
                </div>
                <div class="metric-card">
                    <div class="metric-value">${totalArea.toFixed(2)}</div>
                    <div class="metric-label">Total Area (ha)</div>
                </div>
                <div class="metric-card">
                    <div class="metric-value">${avgLength.toFixed(2)}</div>
                    <div class="metric-label">Average Length (km)</div>
                </div>
                <div class="metric-card">
                    <div class="metric-value">${avgArea.toFixed(2)}</div>
                    <div class="metric-label">Average Area (ha)</div>
                </div>
            </div>
            
            <h4>Route Comparison</h4>
            <table class="analytics-table">
                <thead>
                    <tr>
                        <th>Route Name</th>
                        <th>Length (km)</th>
                        <th>Area (ha)</th>
                        <th>Length vs Avg</th>
                        <th>Description</th>
                    </tr>
                </thead>
                <tbody>
                    ${routeMetrics.map(route => {
                        const lengthDiff = ((route.length - avgLength) / avgLength * 100);
                        const lengthDiffText = lengthDiff > 0 ? 
                            `+${lengthDiff.toFixed(1)}%` : 
                            `${lengthDiff.toFixed(1)}%`;
                        const lengthDiffColor = lengthDiff > 0 ? '#dc3545' : '#28a745';
                        
                        return `
                            <tr>
                                <td><strong>${route.name}</strong></td>
                                <td>${route.lengthFormatted}</td>
                                <td>${route.areaFormatted}</td>
                                <td style="color: ${lengthDiffColor}; font-weight: bold;">${lengthDiffText}</td>
                                <td>${route.description}</td>
                            </tr>
                        `;
                    }).join('')}
                </tbody>
            </table>
            
            <div class="analytics-summary">
                <h4>Key Insights</h4>
                <ul>
                    <li><strong>Shortest Route:</strong> ${shortestRoute?.name} (${shortestRoute?.length.toFixed(2)} km)</li>
                    <li><strong>Longest Route:</strong> ${longestRoute?.name} (${longestRoute?.length.toFixed(2)} km)</li>
                    <li><strong>Length Variation:</strong> ${((longestRoute?.length - shortestRoute?.length) || 0).toFixed(2)} km difference</li>
                    <li><strong>Environmental Impact:</strong> Total corridor area of ${totalArea.toFixed(2)} hectares</li>
                </ul>
            </div>
        `;
    }
    
    exportAnalyticsData() {
        // Simple CSV export of analytics data
        if (!this.currentProject) return;
        
        fetch(`${this.apiBaseUrl}/projects/${this.currentProject.id}/routes/geojson`)
            .then(response => response.json())
            .then(geojsonData => {
                const routes = geojsonData.features || [];
                const rowWidth = this.getProjectRowWidth();
                
                let csvContent = "Route Name,Length (km),Area (ha),Description\n";
                
                routes.forEach(route => {
                    const props = route.properties;
                    const length = props.length_km || 0;
                    const area = (length * 1000 * rowWidth) / 10000;
                    const name = (props.route_name || 'Unnamed Route').replace(/,/g, ';');
                    const desc = (props.route_description || 'No description').replace(/,/g, ';');
                    
                    csvContent += `"${name}",${length.toFixed(2)},${area.toFixed(2)},"${desc}"\n`;
                });
                
                // Download CSV
                const blob = new Blob([csvContent], { type: 'text/csv' });
                const url = window.URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url;
                a.download = `${this.currentProject.project_name || 'pipeline'}_analytics.csv`;
                document.body.appendChild(a);
                a.click();
                document.body.removeChild(a);
                window.URL.revokeObjectURL(url);
                
                alert('Analytics data exported successfully!');
            })
            .catch(error => {
                console.error('Export error:', error);
                alert('Error exporting data: ' + error.message);
            });
    }

    // =============================================================================
    // UTILITY METHODS
    // =============================================================================
    
    getProjectRowWidth() {
        // Get ROW width from current project or form, default to 30m
        if (this.currentProject && this.currentProject.proposed_row_width_m) {
            return parseFloat(this.currentProject.proposed_row_width_m);
        }
        
        // Try to get from form
        const rowWidthInput = document.getElementById('row-width');
        if (rowWidthInput && rowWidthInput.value) {
            return parseFloat(rowWidthInput.value);
        }
        
        // Default to 30 meters
        return 30.0;
    }

    // =============================================================================
    // POSTGIS INTEGRATION METHODS
    // =============================================================================
    
    addSaveProjectButton() {
        // Add save project button to the form
        const formSection = document.querySelector('.form-section');
        if (formSection && !document.getElementById('save-project-btn')) {
            const saveButton = document.createElement('button');
            saveButton.id = 'save-project-btn';
            saveButton.type = 'button';
            saveButton.className = 'form-input';
            saveButton.style.cssText = 'background-color: #2c5aa0; color: white; cursor: pointer; font-weight: bold; margin-top: 10px;';
            saveButton.textContent = 'Save Project';
            saveButton.addEventListener('click', () => this.saveProject());
            
            formSection.appendChild(saveButton);
        }
    }
    
    async saveProject() {
        // Save or update project to PostGIS database
        this.updateProjectInfo();
        
        if (!this.currentProjectData.project_name) {
            alert('Please enter a project name');
            return Promise.reject('Project name required');
        }
        
        const isEditing = this.currentProject && this.currentProject.id;
        
        // Update save button to show loading
        const saveBtn = document.querySelector('button[onclick*="saveProject"], .form-input[style*="background-color: #2c5aa0"]');
        if (saveBtn) {
            saveBtn.textContent = isEditing ? 'Updating...' : 'Saving...';
            saveBtn.disabled = true;
        }
        
        try {
            // First check if API is running
            const healthResponse = await fetch(`${this.apiBaseUrl}/health`, {
                method: 'GET',
                headers: {
                    'Content-Type': 'application/json'
                }
            });
            
            if (!healthResponse.ok) {
                throw new Error('API server is not running. Please start the API server first.');
            }
            
            let response;
            if (isEditing) {
                // Update existing project
                response = await fetch(`${this.apiBaseUrl}/projects/${this.currentProject.id}`, {
                    method: 'PUT',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify(this.currentProjectData)
                });
            } else {
                // Create new project
                response = await fetch(`${this.apiBaseUrl}/projects`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify(this.currentProjectData)
                });
            }
            
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}: ${response.statusText}`);
            }
            
            const result = await response.json();
            
            // API returns project data directly, not wrapped in success/data
            this.currentProject = result;
            console.log('Project saved:', this.currentProject);
            
            const action = isEditing ? 'updated' : 'saved';
            alert(`Project "${this.currentProject.project_name}" ${action} successfully!`);
            
            // Update save button
            if (saveBtn) {
                saveBtn.textContent = isEditing ? 'Project Updated ✓' : 'Project Saved ✓';
                saveBtn.style.backgroundColor = '#28a745';
                saveBtn.disabled = false;
            }
            
            // Refresh the project dropdown to show any changes
            await this.loadExistingProjects();
            
            // Update the dropdown selection to show current project
            const selector = document.getElementById('project-selector');
            if (selector && this.currentProject.id) {
                selector.value = this.currentProject.id;
            }
            
            return this.currentProject;
        } catch (error) {
            console.error('Error saving project:', error);
            
            let errorMessage = 'Error saving project: ';
            if (error.message.includes('Failed to fetch') || error.message.includes('NetworkError')) {
                errorMessage += 'Cannot connect to API server. Please make sure the API server is running on port 5001.';
            } else {
                errorMessage += error.message;
            }
            
            alert(errorMessage);
            
            // Reset save button
            if (saveBtn) {
                saveBtn.textContent = 'Save Project';
                saveBtn.style.backgroundColor = '#2c5aa0';
                saveBtn.disabled = false;
            }
            
            throw error;
        }
    }
    
    async uploadKMLToAPI(file) {
        // Upload KML file to PostGIS API
        if (!this.currentProject) {
            alert('Please save the project first');
            return;
        }
        
        const formData = new FormData();
        formData.append('file', file);
        
        // Add route metadata from form
        const routeName = document.getElementById('option-no').value.trim();
        const routeDescription = document.getElementById('option-benefits').value.trim();
        
        console.log('Uploading KML with metadata:', {
            routeName: routeName,
            routeDescription: routeDescription
        });
        
        if (routeName) {
            formData.append('route_name', routeName);
        }
        if (routeDescription) {
            formData.append('route_description', routeDescription);
        }
        
        try {
            const response = await fetch(`${this.apiBaseUrl}/projects/${this.currentProject.id}/upload-kml`, {
                method: 'POST',
                body: formData
            });
            
            const result = await response.json();
            
            if (result.route) {
                console.log('KML uploaded successfully:', result.route);
                alert(`KML uploaded successfully! Route length: ${result.route.length_km.toFixed(2)} km`);
                
                // Reload routes from database
                await this.loadProjectRoutes(this.currentProject.id);
                
                // Clear file input
                document.getElementById('upload-kml').value = '';
            } else {
                throw new Error(result.error || 'Failed to upload KML');
            }
        } catch (error) {
            console.error('Error uploading KML:', error);
            alert('Error uploading KML: ' + error.message);
        }
    }
    
    async loadProjectRoutes() {
        // Load routes for current project from PostGIS
        if (!this.currentProject) return;
        
        try {
            const response = await fetch(`${this.apiBaseUrl}/projects/${this.currentProject.id}/routes/geojson`);
            const data = await response.json();
            
            if (data.features) {
                this.clearRoutes();
                this.addGeoJSONToMap(data);
                
                // Update route count display
                const routeCount = data.features ? data.features.length : 0;
                console.log(`Loaded ${routeCount} routes from database`);
            }
        } catch (error) {
            console.error('Error loading project routes:', error);
        }
    }
    
    addGeoJSONToMap(geojsonData) {
        // Add GeoJSON data to map
        console.log('addGeoJSONToMap called with:', geojsonData);
        
        if (!geojsonData.features || geojsonData.features.length === 0) {
            console.log('No routes to display');
            return;
        }
        
        console.log('Adding', geojsonData.features.length, 'features to map');
        const colors = ['#ff4444', '#4444ff', '#44ff44', '#ffaa00', '#aa44ff'];
        
        geojsonData.features.forEach((feature, index) => {
            console.log(`Adding feature ${index + 1}:`, feature);
            console.log('Feature geometry:', feature.geometry);
            
            try {
                const vectorSource = new ol.source.Vector({
                    features: new ol.format.GeoJSON().readFeatures({
                        type: 'FeatureCollection',
                        features: [feature]
                    }, {
                        dataProjection: 'EPSG:4326',
                        featureProjection: 'EPSG:3857'
                    })
                });
                
                console.log('Vector source created, features count:', vectorSource.getFeatures().length);
                
                const color = colors[index % colors.length];
                
                const vectorLayer = new ol.layer.Vector({
                    source: vectorSource,
                    style: new ol.style.Style({
                        stroke: new ol.style.Stroke({
                            color: color,
                            width: 4
                        })
                    })
                });
                
                console.log('Adding layer to map with color:', color);
                this.map.addLayer(vectorLayer);
                this.routeLayers[feature.properties.id] = vectorLayer;
                
                // Store route info for display
                const routeInfo = {
                    id: feature.properties.id,
                    name: feature.properties.route_name,
                    option: feature.properties.option_number,
                    length: feature.properties.length_km,
                    color: color
                };
                
                this.currentRoutes.push(routeInfo);
                console.log('Route added successfully:', routeInfo);
                
            } catch (error) {
                console.error('Error adding feature to map:', error);
            }
        });
        
        // Fit map to routes
        this.fitMapToRoutes();
        
        // Update legend with actual route names
        this.updateLegend();
        
        console.log(`Added ${geojsonData.features.length} routes to map`);
    }
    
    async loadProjectFromDatabase(projectId) {
        // Load project from PostGIS database
        try {
            const response = await fetch(`${this.apiBaseUrl}/projects/${projectId}`);
            const data = await response.json();
            
            if (data.success) {
                const project = data.data;
                
                // Populate form fields
                document.getElementById('project-name').value = project.project_name || '';
                document.getElementById('development-year').value = project.development_year || '';
                document.getElementById('row-type').value = project.row_type || '';
                document.getElementById('province').value = project.province_territory || '';
                
                // Handle pipeline diameter
                if (project.pipeline_diameter) {
                    const standardSizes = ['12', '16', '20', '24', '30', '36', '42', '48'];
                    const diameter = project.pipeline_diameter.toString();
                    
                    if (standardSizes.includes(diameter)) {
                        document.getElementById('pipeline-diameter').value = diameter;
                    } else {
                        document.getElementById('pipeline-diameter').value = 'custom';
                        document.getElementById('custom-diameter-group').style.display = 'block';
                        document.getElementById('custom-diameter').value = diameter;
                    }
                }
                
                // Set current project
                this.currentProject = {
                    id: project.id,
                    project_name: project.project_name
                };
                
                // Update save button
                const saveBtn = document.getElementById('save-project-btn');
                if (saveBtn) {
                    saveBtn.textContent = 'Project Loaded ✓';
                    saveBtn.style.backgroundColor = '#28a745';
                }
                
                // Load associated routes
                await this.loadProjectRoutes();
                
                console.log('Project loaded:', project);
            }
        } catch (error) {
            console.error('Error loading project:', error);
        }
    }

    updateLegend() {
        // Update legend with actual route names and colors
        const legendItems = document.querySelector('.legend-items');
        if (!legendItems) return;
        
        // Clear existing legend items
        legendItems.innerHTML = '';
        
        // Add legend items for each current route
        this.currentRoutes.forEach((route, index) => {
            const legendItem = document.createElement('div');
            legendItem.className = 'legend-item';
            
            const colorSpan = document.createElement('span');
            colorSpan.className = 'legend-color';
            colorSpan.style.backgroundColor = route.color;
            
            const labelSpan = document.createElement('span');
            labelSpan.className = 'legend-label';
            labelSpan.textContent = route.name || `Route ${index + 1}`;
            
            legendItem.appendChild(colorSpan);
            legendItem.appendChild(labelSpan);
            legendItems.appendChild(legendItem);
        });
        
        console.log('Legend updated with', this.currentRoutes.length, 'routes');
    }

    // Legacy methods removed - replaced with new PostGIS integration above
}

// Initialize the app when the page loads
document.addEventListener('DOMContentLoaded', () => {
    console.log('OpenLayers version:', ol.VERSION || 'Unknown');
    
    // Wait for layout to be ready
    setTimeout(() => {
        const app = new PipelineMapApp();
        
        // Make app globally available for onclick handlers
        window.pipelineApp = app;
        
        console.log('Pipeline Frontend Application initialized');
    }, 100);
});
