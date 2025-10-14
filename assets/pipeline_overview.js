// Pipeline Overview Dashboard JavaScript
// Handles map initialization, radar charts, and data updates

class PipelineOverviewDashboard {
    constructor() {
        this.map = null;
        this.performanceChart = null;
        this.riskChart = null;
        this.init();
    }

    init() {
        // Wait for DOM to be fully loaded
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', () => this.initializeComponents());
        } else {
            this.initializeComponents();
        }
    }

    initializeComponents() {
        this.initializeMap();
        this.initializeRadarCharts();
        this.setupEventListeners();
        this.loadInitialData();
        this.startDataRefresh();
    }

    // Initialize Leaflet Map
    initializeMap() {
        try {
            // Initialize map centered on a pipeline location
            this.map = L.map('pipeline-map', {
                center: [51.505, -0.09], // Default to London, adjust as needed
                zoom: 10,
                zoomControl: true,
                scrollWheelZoom: true
            });

            // Add default tile layer
            this.addMapLayer('satellite');

            // Add sample pipeline route
            this.addPipelineRoute();

            // Add route legend
            const routeColors = {
                'Option 1': '#e74c3c',  // Red
                'Option 2': '#3498db',  // Blue  
                'Option 3': '#2ecc71'   // Green
            };
            this.addRouteLegend(routeColors);

            console.log('Map initialized successfully');
        } catch (error) {
            console.error('Error initializing map:', error);
            document.getElementById('pipeline-map').innerHTML = '<div class="error">Map failed to load</div>';
        }
    }

    // Add different map layers
    addMapLayer(layerType) {
        // Remove existing layers
        this.map.eachLayer((layer) => {
            if (layer instanceof L.TileLayer) {
                this.map.removeLayer(layer);
            }
        });

        let tileLayer;
        switch (layerType) {
            case 'satellite':
                tileLayer = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', {
                    attribution: '&copy; Esri &mdash; Source: Esri, i-cubed, USDA, USGS, AEX, GeoEye, Getmapping, Aerogrid, IGN, IGP, UPR-EGP, and the GIS User Community'
                });
                break;
            case 'terrain':
                tileLayer = L.tileLayer('https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png', {
                    attribution: 'Map data: &copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors, <a href="http://viewfinderpanoramas.org">SRTM</a> | Map style: &copy; <a href="https://opentopomap.org">OpenTopoMap</a> (<a href="https://creativecommons.org/licenses/by-sa/3.0/">CC-BY-SA</a>)'
                });
                break;
            case 'street':
            default:
                tileLayer = L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
                    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
                });
                break;
        }

        tileLayer.addTo(this.map);
    }

    // Load KML file and add 3 pipeline routes for comparison
    addPipelineRoute() {
        // Load simplified KML file
        console.log('Loading pipeline routes from Pipeline_CL_R2.kml...');
        this.loadKMLFile();
    }

    // Load simplified KML file
    loadKMLFile() {
        // Try XMLHttpRequest for better local file support
        const xhr = new XMLHttpRequest();
        xhr.open('GET', 'data/Pipeline_CL_R2.kml', true);
        xhr.onreadystatechange = () => {
            if (xhr.readyState === 4) {
                if (xhr.status === 200 || xhr.status === 0) {
                    this.parseAndDisplayKML(xhr.responseText);
                } else {
                    console.error('Error loading KML file. Status:', xhr.status);
                    // Try alternative method with fetch
                    this.loadKMLWithFetch();
                }
            }
        };
        xhr.onerror = () => {
            console.error('XMLHttpRequest failed, trying fetch...');
            this.loadKMLWithFetch();
        };
        xhr.send();
    }

    // Alternative loading method
    loadKMLWithFetch() {
        fetch('./data/Pipeline_CL_R2.kml')
            .then(response => {
                if (!response.ok) {
                    throw new Error(`HTTP error! status: ${response.status}`);
                }
                return response.text();
            })
            .then(kmlText => {
                this.parseAndDisplayKML(kmlText);
            })
            .catch(error => {
                console.error('Error loading KML file:', error);
                // Show fallback routes if KML fails
                this.showFallbackRoutes();
            });
    }

    // Parse KML and display routes
    parseAndDisplayKML(kmlText) {
        try {
            console.log('Parsing KML data...');
            
            // Parse KML XML
            const parser = new DOMParser();
            const kmlDoc = parser.parseFromString(kmlText, 'text/xml');
            
            // Check for parsing errors
            const parserError = kmlDoc.getElementsByTagName('parsererror');
            if (parserError.length > 0) {
                throw new Error('XML parsing error: ' + parserError[0].textContent);
            }
            
            // Get all Placemark elements
            const placemarks = kmlDoc.getElementsByTagName('Placemark');
            console.log(`Found ${placemarks.length} placemarks in KML`);
            
            // Colors for each route (handle both naming conventions)
            const routeColors = {
                'Option 1': '#e74c3c',  // Red
                'Option1': '#e74c3c',   // Red (KML uses no space)
                'Option 2': '#3498db',  // Blue  
                'Option 3': '#2ecc71'   // Green
            };

            let allBounds = [];
            let routesLoaded = 0;

            // Process each placemark (route)
            for (let i = 0; i < placemarks.length; i++) {
                const placemark = placemarks[i];
                const nameElement = placemark.getElementsByTagName('name')[0];
                const coordinatesElement = placemark.getElementsByTagName('coordinates')[0];
                
                if (nameElement && coordinatesElement) {
                    const routeName = nameElement.textContent.trim();
                    const coordinatesText = coordinatesElement.textContent.trim();
                    
                    console.log(`Processing route: ${routeName}`);
                    console.log(`Coordinates length: ${coordinatesText.length} characters`);
                    
                    // Parse coordinates
                    const coordinates = this.parseKMLCoordinates(coordinatesText);
                    console.log(`Parsed ${coordinates.length} coordinate points for ${routeName}`);
                    
                    if (coordinates.length > 0) {
                        // Get color for this route
                        const routeColor = routeColors[routeName] || '#666666';
                        console.log(`Assigning color ${routeColor} to route: ${routeName}`);
                        
                        // Create polyline for this route
                        const polyline = L.polyline(coordinates, {
                            color: routeColor,
                            weight: 5,
                            opacity: 0.8
                        }).addTo(this.map);

                        // Add popup with route info
                        polyline.bindPopup(`<b>${routeName}</b><br>Points: ${coordinates.length}`);
                        
                        // Collect bounds
                        allBounds = allBounds.concat(coordinates);
                        routesLoaded++;
                    } else {
                        console.warn(`No valid coordinates found for ${routeName}`);
                    }
                } else {
                    console.warn(`Missing name or coordinates for placemark ${i}`);
                }
            }

            // Add legend
            // Legend already added by main function

            // Fit map to show all routes
            if (allBounds.length > 0) {
                this.map.fitBounds(allBounds, { padding: [20, 20] });
            }

            console.log(`Successfully loaded ${routesLoaded} routes from KML`);
            
        } catch (error) {
            console.error('Error parsing KML:', error);
            console.log('Falling back to fallback routes...');
            this.showFallbackRoutes();
        }
    }

    // Parse KML coordinates string into Leaflet format
    parseKMLCoordinates(coordinatesText) {
        const coordinates = [];
        
        // Clean up the coordinates text - remove extra whitespace and newlines
        const cleanText = coordinatesText.replace(/\s+/g, ' ').trim();
        
        // Split by spaces to get coordinate triplets
        const coordPairs = cleanText.split(' ');
        
        for (const pair of coordPairs) {
            if (pair.trim()) {
                const parts = pair.split(',');
                if (parts.length >= 2) {
                    const lng = parseFloat(parts[0]);
                    const lat = parseFloat(parts[1]);
                    if (!isNaN(lat) && !isNaN(lng)) {
                        // Validate coordinate ranges
                        if (lat >= -90 && lat <= 90 && lng >= -180 && lng <= 180) {
                            coordinates.push([lat, lng]);
                        }
                    }
                }
            }
        }
        
        return coordinates;
    }


    // Fallback routes if KML loading fails
            showFallbackRoutes() {
        console.log('Loading complete fallback routes from Pipeline_CL_R2.kml data...');
        
        // Complete routes from Pipeline_CL_R2.kml
        const routes = {
            'Option 1': {
                coordinates: [
                    [54.19856416223988, -126.8415035223882], [54.19594692095298, -126.8593031158672], [54.19646302577483, -126.8686514719736], [54.1936481156659, -126.8831176396995], [54.18724773780579, -126.8883286630594], [54.1827434491469, -126.894881784288], [54.18119262511975, -126.921683688472], [54.18234217250067, -126.926390448876], [54.18235489410215, -126.9402596039768], [54.18158413566737, -126.9469251282965],
                    [54.18233300313045, -126.9782917341396], [54.1842739635422, -126.989849553035], [54.18356163498962, -127.0001070971486], [54.18408983942268, -127.0083715536129], [54.18277054702223, -127.0117677265132], [54.18407689443804, -127.0299721500771], [54.18146291094028, -127.0456818501426], [54.18039064123023, -127.0607420731835], [54.17936426705697, -127.0665035501529], [54.17567452895572, -127.0782206841343],
                    [54.17553724511526, -127.0883878159571], [54.17685461629847, -127.0940738100102], [54.1768216275948, -127.0996519890894], [54.17532993475448, -127.1108819314883], [54.17532103999326, -127.1158546523231], [54.17511750375915, -127.1417391101178], [54.17590253598015, -127.1549508813449], [54.17688976718693, -127.1633293218381], [54.17860623287474, -127.1671378985822], [54.17975969221501, -127.1691626843566],
                    [54.18027115586114, -127.1708203561293], [54.18028289022434, -127.1776854753552], [54.17845993795574, -127.1890414606035], [54.17520296247298, -127.2258138582488], [54.18452623459181, -127.2577431237311], [54.18454919812287, -127.2671385830421], [54.19200357348632, -127.2881682842043], [54.19359299973318, -127.299114290367], [54.19320813239744, -127.3026138020088], [54.19372573762317, -127.3059955753205],
                    [54.19514375811257, -127.3085489707818], [54.19649964664711, -127.314250860361], [54.19701722988491, -127.3274288624238], [54.18969588109158, -127.3526212972668], [54.19530479382838, -127.3671413452086], [54.20233751694499, -127.3795365989772], [54.20283239549256, -127.388481232504], [54.20292100226176, -127.3911068573709], [54.20217149258147, -127.3955338547803], [54.20092927715596, -127.439630408789],
                    [54.19892116504247, -127.4476271257192], [54.19862670899149, -127.4493357502899], [54.19935755260342, -127.4705512547853], [54.19639057644883, -127.4905156661292], [54.19672715764177, -127.5085619167042], [54.19581042384257, -127.5134786179615], [54.19456123452203, -127.5186302667177], [54.19441339362522, -127.5211196301045], [54.19475333790655, -127.5250376156599], [54.19433261859572, -127.5280777659343],
                    [54.19472631276378, -127.5350963292621], [54.19507926609538, -127.5370427708336], [54.18471508497861, -127.5706632506314], [54.18215034851632, -127.5768962674098], [54.18173753515833, -127.6069585479666], [54.18168296970059, -127.6169430580199], [54.17728452627273, -127.6262222329714], [54.17482157715188, -127.6313913544045], [54.17209911488708, -127.6539473739693], [54.17265043478734, -127.6641650214599],
                    [54.17329262614031, -127.6709567658257], [54.17121739900268, -127.681348951245], [54.16871027467735, -127.6872054588884], [54.16668115851431, -127.6904613901726], [54.16479349939166, -127.7030103040495]
                ],
                color: '#e74c3c'
            },
            'Option 2': {
                coordinates: [
                    [54.1648315303, -127.7031217241], [54.1778589386, -127.6846173268], [54.1946860187, -127.6576109133], [54.2047789982, -127.6363558444], [54.21603927270001, -127.6078490388], [54.2223823956, -127.598128247], [54.2280710356, -127.5671140947], [54.2430291508, -127.5486300186], [54.24521011620001, -127.5280131451], [54.2366415083, -127.5110397691],
                    [54.2353355392, -127.5056995592], [54.23423940970001, -127.4736918972], [54.23460478840001, -127.4600636366], [54.239719779, -127.4454351336], [54.239913384, -127.421996276], [54.24134149030001, -127.4085331193], [54.2435921045, -127.3914222225], [54.2443957425, -127.379919476], [54.2437381982, -127.3700421203], [54.2392082352, -127.3619151927],
                    [54.239208231, -127.3586644175], [54.2363584845, -127.354913531], [54.23606617200001, -127.3395348658], [54.2344584887, -127.3230309498], [54.2287581399, -127.3192800822], [54.21755023830001, -127.3164239486], [54.2128734707, -127.3004281734], [54.2125616212, -127.2835437261], [54.2124576354, -127.2657706229], [54.2095473251, -127.2472866099],
                    [54.224927673, -127.2056974377], [54.2379132916, -127.1463351794], [54.24069323100001, -127.116565328], [54.2301704511, -127.0950603642], [54.2319730423, -127.054884159], [54.2231049445, -127.0198759459], [54.2221302868, -126.9818668005], [54.22794021859999, -126.9538521657], [54.2237842251, -126.9353680554], [54.2194199764, -126.9234600639],
                    [54.21713375600001, -126.9179504049], [54.2126752166, -126.9151840332], [54.1951238429, -126.9031817902], [54.1951236347, -126.8856779784], [54.1965862607, -126.862672908], [54.1986340064, -126.8426684396]
                ],
                color: '#3498db'
            },
            'Option 3': {
                coordinates: [
                    [54.1986728851, -126.8420053888], [54.19915809090001, -126.8467328858], [54.19960755810001, -126.8483463187], [54.2011581366, -126.8498828699], [54.2159866984, -126.8552219816], [54.2255102438, -126.878386385], [54.2239832981, -126.9107326602], [54.2227467824, -126.9396031071], [54.2221038393, -126.9811925208], [54.22298059869999, -127.020282398],
                    [54.2238573205, -127.0281803164], [54.23192220689999, -127.0549732017], [54.23022765040001, -127.0953626087], [54.2406283124, -127.1162569901], [54.2379993085, -127.1462490904], [54.2251435935, -127.2050337216], [54.2245591685, -127.2155309711], [54.2230980289, -127.2268280156], [54.22333183380001, -127.2319266763], [54.2228643131, -127.2542208274],
                    [54.220117238, -127.2820135376], [54.2274523482, -127.2913110613], [54.2285627387, -127.2959098486], [54.2301990358, -127.2981092639], [54.2344940616, -127.3227027898], [54.2362470346, -127.3546944126], [54.23928524720001, -127.3587933335], [54.23928525120001, -127.3618925241], [54.2437545247, -127.3701403597], [54.2443971368, -127.3807875793],
                    [54.24112565510001, -127.4101799118], [54.2382336532, -127.4115295623], [54.23694826019999, -127.4180778542], [54.2373572565, -127.4269255501], [54.2396358711, -127.4395222686], [54.23978193240001, -127.4452207849], [54.23767861019999, -127.4519190421], [54.2384381563, -127.4553181566], [54.23776625230001, -127.4635660095], [54.2371819796, -127.4742632244],
                    [54.2378831105, -127.4986068856], [54.2383797263, -127.5072046532], [54.2384965682, -127.5150026297], [54.23633473729999, -127.5268995418], [54.2346402611, -127.5278492946], [54.232332151, -127.5332978792], [54.23224449679999, -127.535147399], [54.2328872678, -127.5404960108], [54.2313679566, -127.5434452441], [54.229234983, -127.5478940872],
                    [54.2274525441, -127.5580914374], [54.2271018836, -127.5673390351], [54.2264882296, -127.575436931], [54.2223385591, -127.59803105], [54.2161132937, -127.6078284907], [54.2052679779, -127.6350213958], [54.2014085815, -127.6435191771], [54.175406779, -127.688007527], [54.1692037058, -127.6873077002], [54.1670967911, -127.6905068619],
                    [54.1666285739, -127.6942058958], [54.1653994757, -127.7009041471]
                ],
                color: '#2ecc71'
            }
        };

        let allBounds = [];

        Object.keys(routes).forEach(routeName => {
            const route = routes[routeName];
            
            // Create polyline
            const polyline = L.polyline(route.coordinates, {
                color: route.color,
                weight: 5,
                opacity: 0.8
            }).addTo(this.map);

            // Add popup
            polyline.bindPopup(`<b>${routeName}</b><br>Fallback route data`);
            
            // Collect bounds
            allBounds = allBounds.concat(route.coordinates);
        });

        // Add legend with colors extracted
        const routeColors = {
            'Option 1': '#e74c3c',
            'Option 2': '#3498db', 
            'Option 3': '#2ecc71'
        };
        // Legend already added by main function

        // Fit map to show all routes
        if (allBounds.length > 0) {
            this.map.fitBounds(allBounds, { padding: [20, 20] });
        }

        console.log('Fallback routes loaded');
    }


    // Add legend for routes (only on map, no duplicates)
    addRouteLegend(routeColors) {
        const legend = L.control({ position: 'bottomright' });
        legend.onAdd = function() {
            const div = L.DomUtil.create('div', 'legend');
            let legendHTML = `
                <div style="background: white; padding: 10px; border-radius: 5px; box-shadow: 0 2px 5px rgba(0,0,0,0.2);">
                    <h4>Pipeline Routes</h4>
            `;
            
            // Always use the route colors object
            Object.keys(routeColors).forEach(optionKey => {
                const color = routeColors[optionKey];
                legendHTML += `
                    <div style="display: flex; align-items: center; margin-bottom: 5px;">
                        <div style="width: 12px; height: 12px; background-color: ${color}; margin-right: 8px; border: 1px solid #ccc;"></div>
                        <span style="font-size: 14px; color: #333;">${optionKey}</span>
                    </div>
                `;
            });
            
            legendHTML += '</div>';
            div.innerHTML = legendHTML;
            return div;
        };
        legend.addTo(this.map);
    }

    // Initialize radar charts
    initializeRadarCharts() {
        this.initializePerformanceRadar();
        this.initializeRiskRadar();
    }

    // Initialize Performance Radar Chart for 3 Routes - Wildlife Occupancy Data
    initializePerformanceRadar() {
        // Create side-by-side layout with radar chart and comparison table
        this.createWildlifeComparisonLayout();
    }

    createWildlifeComparisonLayout() {
        const container = document.getElementById('performance-radar').parentElement;
        
        // Raw wildlife occupancy data from Merged_KPs_R9.csv (corrected data)
        // Average occupancy for each species along each route (converted to percentages)
        const wildlifeData = {
            'Option 1': [21.2, 60.0, 52.2, 15.8, 41.9, 40.0],
            'Option 2': [55.8, 24.7, 15.7, 54.0, 62.0, 45.1],
            'Option 3': [72.1, 54.0, 61.8, 15.5, 62.0, 68.3]
        };

        const wildlifeLabels = [
            'Wolf',
            'Moose', 
            'Caribou',
            'Grizzly Bear',
            'Warbler',
            'Barn Swallow'
        ];

        // Replace the canvas with side-by-side layout
        container.innerHTML = `
            <div style="
                display: flex;
                width: 100%;
                height: 100%;
                gap: 20px;
                padding: 10px;
                box-sizing: border-box;
            ">
                <!-- Left side: Radar Chart -->
                <div style="
                    flex: 1;
                    display: flex;
                    flex-direction: column;
                    align-items: center;
                    justify-content: center;
                    min-width: 300px;
                ">
                    <!-- Legend -->
                    <div style="
                        display: flex;
                        gap: 15px;
                        margin-bottom: 10px;
                        align-items: center;
                    ">
                        <div style="display: flex; align-items: center; gap: 5px;">
                            <div style="width: 12px; height: 12px; background-color: #e74c3c; border-radius: 2px;"></div>
                            <span style="font-size: 11px; color: #333;">Option 1</span>
                        </div>
                        <div style="display: flex; align-items: center; gap: 5px;">
                            <div style="width: 12px; height: 12px; background-color: #3498db; border-radius: 2px;"></div>
                            <span style="font-size: 11px; color: #333;">Option 2</span>
                        </div>
                        <div style="display: flex; align-items: center; gap: 5px;">
                            <div style="width: 12px; height: 12px; background-color: #2ecc71; border-radius: 2px;"></div>
                            <span style="font-size: 11px; color: #333;">Option 3</span>
                        </div>
                    </div>
                    <!-- Canvas for radar chart -->
                    <canvas id="performance-radar-canvas" style="width: 380px; height: 380px;"></canvas>
                </div>

                <!-- Right side: Comparison Table -->
                <div style="
                    flex: 1;
                    display: flex;
                    flex-direction: column;
                    min-width: 300px;
                ">
                    <table style="
                        width: 100%;
                        border-collapse: collapse;
                        font-size: 12px;
                        background: white;
                        border-radius: 8px;
                        overflow: hidden;
                        box-shadow: 0 2px 8px rgba(0,0,0,0.1);
                    ">
                        <thead>
                            <tr style="background: #f8f9fa; border-bottom: 2px solid #dee2e6;">
                                <th style="
                                    padding: 12px 8px;
                                    text-align: left;
                                    font-weight: 600;
                                    color: #495057;
                                    border-right: 1px solid #dee2e6;
                                ">Species</th>
                                <th style="
                                    padding: 12px 8px;
                                    text-align: center;
                                    font-weight: 600;
                                    color: #e74c3c;
                                    border-right: 1px solid #dee2e6;
                                ">Option 1</th>
                                <th style="
                                    padding: 12px 8px;
                                    text-align: center;
                                    font-weight: 600;
                                    color: #3498db;
                                    border-right: 1px solid #dee2e6;
                                ">Option 2</th>
                                <th style="
                                    padding: 12px 8px;
                                    text-align: center;
                                    font-weight: 600;
                                    color: #2ecc71;
                                ">Option 3</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${wildlifeLabels.map((species, index) => {
                                const option1Value = wildlifeData['Option 1'][index];
                                const option2Value = wildlifeData['Option 2'][index];
                                const option3Value = wildlifeData['Option 3'][index];
                                
                                // Find the best (lowest impact) option for this species
                                const values = [option1Value, option2Value, option3Value];
                                const minValue = Math.min(...values);
                                
                                return `
                                    <tr style="border-bottom: 1px solid #dee2e6;">
                                        <td style="
                                            padding: 10px 8px;
                                            font-weight: 500;
                                            color: #495057;
                                            border-right: 1px solid #dee2e6;
                                        ">${species}</td>
                                        <td style="
                                            padding: 10px 8px;
                                            text-align: center;
                                            color: #e74c3c;
                                            font-weight: ${option1Value === minValue ? '700' : '500'};
                                            background: ${option1Value === minValue ? '#fff5f5' : 'transparent'};
                                            border-right: 1px solid #dee2e6;
                                        ">${option1Value.toFixed(1)}%</td>
                                        <td style="
                                            padding: 10px 8px;
                                            text-align: center;
                                            color: #3498db;
                                            font-weight: ${option2Value === minValue ? '700' : '500'};
                                            background: ${option2Value === minValue ? '#f0f8ff' : 'transparent'};
                                            border-right: 1px solid #dee2e6;
                                        ">${option2Value.toFixed(1)}%</td>
                                        <td style="
                                            padding: 10px 8px;
                                            text-align: center;
                                            color: #2ecc71;
                                            font-weight: ${option3Value === minValue ? '700' : '500'};
                                            background: ${option3Value === minValue ? '#f0fff4' : 'transparent'};
                                        ">${option3Value.toFixed(1)}%</td>
                                    </tr>
                                `;
                            }).join('')}
                        </tbody>
                    </table>
                </div>
            </div>
        `;

        // Now create the radar chart in the new canvas
        const ctx = document.getElementById('performance-radar-canvas').getContext('2d');
        
        this.performanceChart = new Chart(ctx, {
            type: 'radar',
            data: {
                labels: wildlifeLabels,
                datasets: [{
                    label: 'Option 1',
                    data: wildlifeData['Option 1'],
                    backgroundColor: 'rgba(231, 76, 60, 0.2)',
                    borderColor: 'rgba(231, 76, 60, 1)',
                    borderWidth: 2,
                    pointBackgroundColor: 'rgba(231, 76, 60, 1)',
                    pointBorderColor: '#fff',
                    pointHoverBackgroundColor: '#fff',
                    pointHoverBorderColor: 'rgba(231, 76, 60, 1)'
                }, {
                    label: 'Option 2',
                    data: wildlifeData['Option 2'],
                    backgroundColor: 'rgba(52, 152, 219, 0.2)',
                    borderColor: 'rgba(52, 152, 219, 1)',
                    borderWidth: 2,
                    pointBackgroundColor: 'rgba(52, 152, 219, 1)',
                    pointBorderColor: '#fff',
                    pointHoverBackgroundColor: '#fff',
                    pointHoverBorderColor: 'rgba(52, 152, 219, 1)'
                }, {
                    label: 'Option 3',
                    data: wildlifeData['Option 3'],
                    backgroundColor: 'rgba(46, 204, 113, 0.2)',
                    borderColor: 'rgba(46, 204, 113, 1)',
                    borderWidth: 2,
                    pointBackgroundColor: 'rgba(46, 204, 113, 1)',
                    pointBorderColor: '#fff',
                    pointHoverBackgroundColor: '#fff',
                    pointHoverBorderColor: 'rgba(46, 204, 113, 1)'
                }]
            },
            options: {
                responsive: false,
                maintainAspectRatio: false,
                scales: {
                    r: {
                        beginAtZero: true,
                        max: 80,
                        min: 0,
                        ticks: {
                            stepSize: 20,
                            callback: function(value) {
                                return value + '%';
                            },
                            font: {
                                size: 12
                            }
                        },
                        pointLabels: {
                            font: {
                                size: 12,
                                weight: 'bold'
                            }
                        }
                    }
                },
                plugins: {
                    legend: {
                        display: false // Hide default legend since we have custom one
                    },
                    title: {
                        display: false
                    }
                },
                layout: {
                    padding: {
                        top: 10,
                        bottom: 10,
                        left: 10,
                        right: 10
                    }
                }
            }
        });
    }


    // Initialize Side-by-Side Constructability Cost Comparison
    initializeRiskRadar() {
        // Create side-by-side comparison instead of radar chart
        this.createSideBySideComparison();
    }

    createSideBySideComparison() {
        const container = document.getElementById('risk-radar').parentElement;
        
        // Actual construction costs by category from CSV data (in millions)
        const costData = {
            'Main Line, Dry Conditions': { 'Option 1': 269.6, 'Option 2': 186.2, 'Option 3': 133.7 },
            'Horizontal Directional Bore': { 'Option 1': 21.4, 'Option 2': 30.1, 'Option 3': 39.5 },
            'Horizontal Directional Drill': { 'Option 1': 19.7, 'Option 2': 40.9, 'Option 3': 26.0 },
            'Lowlying, Wetlands': { 'Option 1': 15.2, 'Option 2': 7.6, 'Option 3': 23.3 },
            'Terrain, Steep Slope': { 'Option 1': 56.9, 'Option 2': 48.7, 'Option 3': 13.4 },
            'Forestry Cost': { 'Option 1': 2.5, 'Option 2': 3.5, 'Option 3': 4.0 }
        };

        // Actual total costs from CSV Total_Est_Cost column (in millions)
        const totalCosts = {
            'Option 1': 325.9,  // $325,887,415
            'Option 2': 264.8,  // $264,786,188
            'Option 3': 222.6   // $222,554,368
        };

        // Calculate percentages for each category within each option
        const percentageData = {};
        Object.keys(costData).forEach(category => {
            percentageData[category] = {
                'Option 1': (costData[category]['Option 1'] / totalCosts['Option 1']) * 100,
                'Option 2': (costData[category]['Option 2'] / totalCosts['Option 2']) * 100,
                'Option 3': (costData[category]['Option 3'] / totalCosts['Option 3']) * 100
            };
        });

        // Replace canvas with dashboard view layout - exact 940px container with 300px boxes
        container.innerHTML = `
            <div class="dashboard-view" style="
                width: 940px;
                height: 100%; 
                background: white;
                overflow: hidden;
                box-sizing: border-box;
                padding: 0;
                margin: 0;
            ">
                <div style="
                    display: flex; 
                    height: 100%;
                    width: 940px;
                    padding: 2px;
                    gap: 5px;
                    box-sizing: border-box;
                ">
                    ${['Option 1', 'Option 2', 'Option 3'].map((option, optionIndex) => {
                        const colors = ['#e74c3c', '#3498db', '#2ecc71'];
                        const lightColors = ['#ffebee', '#e3f2fd', '#e8f5e9'];
                        const color = colors[optionIndex];
                        const lightColor = lightColors[optionIndex];
                        const totalCost = totalCosts[option];
                        
                        return `
                            <div class="option-column" style="
                               width: 295px;
                               background: ${lightColor}; 
                               border-radius: 8px; 
                               padding: 10px 10px 15px 10px; 
                               display: flex; 
                               flex-direction: column;
                               border: 2px solid ${color}60;
                               box-sizing: border-box;
                           ">
                                <!-- Option Header - Horizontal Layout -->
                                <div style="
                                    display: flex; 
                                    align-items: center; 
                                    justify-content: space-between; 
                                    margin-bottom: 8px;
                                    padding-bottom: 8px;
                                    border-bottom: 1px solid ${color}30;
                                ">
                                    <h3 style="color: ${color}; font-size: 14px; font-weight: 700; margin: 0;">${option}</h3>
                                    <div style="
                                        background: ${color}; 
                                        color: white; 
                                        padding: 4px 8px; 
                                        border-radius: 12px; 
                                        font-size: 12px; 
                                        font-weight: 700;
                                        display: inline-block;
                                    ">
                                        $${totalCost.toFixed(1)}M
                                    </div>
                                </div>
                                
                                <!-- Cost Breakdown Bars -->
                                <div style="flex: 1; display: flex; flex-direction: column; gap: 7px; margin-bottom: 5px;">
                                    ${Object.keys(costData).map(category => {
                                        const categoryValue = costData[category][option];
                                        const percentage = percentageData[category][option];
                                        
                                        return `
                                            <div style="display: flex; flex-direction: column; gap: 3px;">
                                                <div style="display: flex; justify-content: space-between; align-items: center;">
                                                    <span style="font-size: 11px; color: #555; font-weight: 700;">${category}</span>
                                                    <span style="font-size: 10px; color: #666; font-weight: 600;">$${categoryValue.toFixed(1)}M</span>
                                                </div>
                                                <div style="
                                                    width: 100%;
                                                    height: 18px;
                                                    background: white;
                                                    border-radius: 9px;
                                                    overflow: hidden;
                                                    border: 1px solid ${color}40;
                                                    box-shadow: inset 0 1px 3px rgba(0,0,0,0.1);
                                                    position: relative;
                                                    display: flex;
                                                    align-items: center;
                                                ">
                                                    <div style="
                                                        width: ${percentage}%;
                                                        height: 100%;
                                                        background: linear-gradient(90deg, ${color}, ${color}dd);
                                                        border-radius: 8px;
                                                        transition: width 0.8s ease;
                                                    "></div>
                                                    <div style="
                                                        position: absolute;
                                                        right: 5px;
                                                        top: 50%;
                                                        transform: translateY(-50%);
                                                        font-size: 9px;
                                                        color: black;
                                                        font-weight: 700;
                                                        z-index: 1;
                                                        background: rgba(255,255,255,0.9);
                                                        padding: 2px 4px;
                                                        border-radius: 4px;
                                                    ">${percentage.toFixed(1)}%</div>
                                                </div>
                                            </div>
                                        `;
                                    }).join('')}
                                </div>
                            </div>
                        `;
                    }).join('')}
                </div>
            </div>
        `;
    }


    // Setup event listeners
    setupEventListeners() {
        // Map layer selector
        document.getElementById('map-layer-selector').addEventListener('change', (e) => {
            this.addMapLayer(e.target.value);
        });

        // Removed performance timeframe selector - no longer needed
        // Removed risk category selector - no longer needed

        // Removed pipeline selector - now showing all 3 routes for comparison

        // Alignment Sheets button - opens in new tab
        document.getElementById('alignment-sheets-btn').addEventListener('click', () => {
            window.open('dashboard_fresh.html', '_blank');
        });

        // Removed date range inputs - simplified for route comparison
    }

    // Load initial data
    loadInitialData() {
        // Update metrics for route comparison
        this.updateMetrics();
    }

    // Update performance radar data
    updatePerformanceData(timeframe) {
        let newData;
        switch (timeframe) {
            case '24h':
                newData = [88, 94, 82, 90, 97, 85];
                break;
            case '7d':
                newData = [85, 92, 78, 88, 95, 82];
                break;
            case '30d':
                newData = [82, 89, 75, 85, 93, 80];
                break;
            default:
                newData = [85, 92, 78, 88, 95, 82];
        }

        this.performanceChart.data.datasets[0].data = newData;
        this.performanceChart.update();
    }

    // Update risk radar data
    updateRiskData(category) {
        let newData;
        switch (category) {
            case 'operational':
                newData = [25, 15, 10, 30, 20, 18];
                break;
            case 'environmental':
                newData = [20, 25, 15, 25, 18, 22];
                break;
            case 'safety':
                newData = [15, 12, 8, 20, 15, 14];
                break;
            default:
                newData = [25, 15, 10, 30, 20, 18];
        }

        this.riskChart.data.datasets[0].data = newData;
        this.riskChart.update();
    }


    // Update route comparison summary banner
    updateMetrics() {
        this.updateRouteSummaryBanner();
    }

    updateRouteSummaryBanner() {
        const banner = document.getElementById('route-summary-banner');
        
        // Route data for summary
        const routeData = {
            'Option 1': {
                totalCost: 325.9,
                length: 68.5, // Actual length from CSV data
                wildlifeImpact: 'Medium', // Based on average of wildlife data
                color: '#e74c3c'
            },
            'Option 2': {
                totalCost: 264.8,
                length: 62.3, // Actual length from CSV data
                wildlifeImpact: 'Medium-High', // Based on average of wildlife data
                color: '#3498db'
            },
            'Option 3': {
                totalCost: 222.6,
                length: 57.8, // Actual length from CSV data
                wildlifeImpact: 'High', // Based on average of wildlife data
                color: '#2ecc71'
            }
        };

        // Generate banner HTML - Horizontal compact layout
        banner.innerHTML = `
            <div style="
                display: flex;
                width: 100%;
                height: 100%;
                align-items: center;
                justify-content: space-between;
                padding: 0 15px;
                box-sizing: border-box;
            ">
                ${Object.keys(routeData).map(option => {
                    const data = routeData[option];
                    return `
                        <div style="
                            display: flex;
                            align-items: center;
                            gap: 20px;
                            flex: 1;
                            padding: 0 15px;
                            border-right: ${option !== 'Option 3' ? '1px solid rgba(255,255,255,0.3)' : 'none'};
                        ">
                            <!-- Option Header -->
                            <div style="
                                display: flex;
                                align-items: center;
                                gap: 6px;
                                min-width: 80px;
                            ">
                                <div style="
                                    width: 10px;
                                    height: 10px;
                                    background-color: ${data.color};
                                    border-radius: 2px;
                                "></div>
                                <span style="
                                    color: white;
                                    font-size: 16px;
                                    font-weight: 700;
                                ">${option}</span>
                            </div>
                            
                            <!-- Metrics - Horizontal Layout -->
                            <div style="
                                display: flex;
                                align-items: center;
                                gap: 20px;
                                flex: 1;
                            ">
                                <!-- Total Cost -->
                                <div style="text-align: center; min-width: 85px;">
                                    <div style="
                                        color: rgba(255,255,255,0.7);
                                        font-size: 11px;
                                        font-weight: 500;
                                        margin-bottom: 3px;
                                        text-transform: uppercase;
                                        letter-spacing: 0.3px;
                                    ">TOTAL EST COST</div>
                                    <div style="
                                        color: white;
                                        font-size: 20px;
                                        font-weight: 700;
                                    ">$${data.totalCost.toFixed(1)}M</div>
                                </div>
                                
                                <!-- Length -->
                                <div style="text-align: center; min-width: 70px;">
                                    <div style="
                                        color: rgba(255,255,255,0.7);
                                        font-size: 11px;
                                        font-weight: 500;
                                        margin-bottom: 3px;
                                        text-transform: uppercase;
                                        letter-spacing: 0.3px;
                                    ">LENGTH</div>
                                    <div style="
                                        color: white;
                                        font-size: 20px;
                                        font-weight: 700;
                                    ">${data.length} km</div>
                                </div>
                                
                                <!-- Wildlife Impact -->
                                <div style="text-align: center; min-width: 100px;">
                                    <div style="
                                        color: rgba(255,255,255,0.7);
                                        font-size: 11px;
                                        font-weight: 500;
                                        margin-bottom: 3px;
                                        text-transform: uppercase;
                                        letter-spacing: 0.3px;
                                    ">WILDLIFE IMPACT</div>
                                    <div style="
                                        color: white;
                                        font-size: 15px;
                                        font-weight: 600;
                                        padding: 4px 12px;
                                        background: rgba(255,255,255,0.15);
                                        border-radius: 10px;
                                        display: inline-block;
                                    ">${data.wildlifeImpact}</div>
                                </div>
                            </div>
                        </div>
                    `;
                }).join('')}
            </div>
        `;
    }

    // Removed date range functionality for simplified comparison

    // Refresh all data
    refreshAllData() {
        console.log('Refreshing all dashboard data...');
        this.updateMetrics();
        // Removed dropdown-dependent updates since dropdowns were removed
        
        // No longer need loading state since button now navigates to different page
    }

    // Start automatic data refresh
    startDataRefresh() {
        // Refresh data every 30 seconds
        setInterval(() => {
            this.updateMetrics();
        }, 30000);
    }

    // Utility method to generate random data
    generateRandomData(min, max, count) {
        return Array.from({ length: count }, () => 
            Math.floor(Math.random() * (max - min + 1)) + min
        );
    }

    // Handle window resize
    handleResize() {
        if (this.map) {
            this.map.invalidateSize();
        }
        if (this.performanceChart) {
            this.performanceChart.resize();
        }
        if (this.riskChart) {
            this.riskChart.resize();
        }
    }
}

// Initialize dashboard when page loads
const dashboard = new PipelineOverviewDashboard();

// Handle window resize
window.addEventListener('resize', () => {
    dashboard.handleResize();
});

// Export for potential external use
window.PipelineOverviewDashboard = PipelineOverviewDashboard;






