document.addEventListener('DOMContentLoaded', () => {
    console.log('🚀 Dashboard script starting...');
    
    // API Configuration
    const API_BASE_URL = 'http://localhost:5001/api';
    
    // Initialize weather widget (with error handling)
    try {
        initializeWeatherWidget();
    } catch (error) {
        console.warn('⚠️ Weather widget disabled due to error:', error.message);
        // Set fallback weather display
        const tempElement = document.getElementById('weather-temp');
        const conditionElement = document.getElementById('weather-condition');
        if (tempElement) tempElement.textContent = '--°C';
        if (conditionElement) conditionElement.textContent = 'Weather unavailable';
    }
    
    const routeSelection = document.getElementById('route-selection');
    const spreadNo = document.getElementById('spread-no');
    const kpStartSlider = document.getElementById('kp-start-slider');
    const kpEndSlider = document.getElementById('kp-end-slider');
    const kpStartValue = document.getElementById('kp-start-value');
    const kpEndValue = document.getElementById('kp-end-value');

    console.log('✅ DOM elements found:', {
        routeSelection: !!routeSelection,
        spreadNo: !!spreadNo,
        kpStartSlider: !!kpStartSlider,
        kpEndSlider: !!kpEndSlider,
        kpStartValue: !!kpStartValue,
        kpEndValue: !!kpEndValue
    });

    let allData = [];
    let currentProjects = [];
    let currentRoutes = [];
    let selectedProjectId = null;
    let selectedRouteId = null;
    
    // Show loading message immediately
    const dataSummary = document.getElementById('data-summary');
    const additionalCharts = document.getElementById('additional-charts');
    
    if (dataSummary) {
        dataSummary.innerHTML = '<div class="loading-message">🔄 Loading pipeline data...</div>';
    }
    if (additionalCharts) {
        additionalCharts.innerHTML = '';
    }
    let pipelineMap = null;
    let pipelineLayer = null;
    let kpMarkersLayer = null;
    let satelliteLayer = null;
    let terrainLayer = null;
    let shapefileLayer = null; // Background centerline from KML
    let kmlCenterlines = {}; // Store KML centerlines by route option
    let vectorSource = null; // OpenLayers vector source for pipeline data
    let vectorLayer = null; // OpenLayers vector layer
    let currentKpMarkers = []; // Store current KP markers for zoom updates
    
    // Define colors for different route options
    const routeColors = {
        'Option 1': '#003366',  // Dark blue
        'Option 2': '#FF6B35',  // Orange
        'Option 3': '#4CAF50',  // Green
        'Option 4': '#9C27B0',  // Purple
        'Option 5': '#F44336',  // Red
        'Option 6': '#00BCD4',  // Cyan
        'Option 7': '#FF9800',  // Amber
        'Option 8': '#795548'   // Brown
    };
    
    // Define coordinate system transformations
    // EPSG:3156 - NAD83(CSRS) / UTM zone 9N (confirmed from EPSG registry)
    const epsg3156 = '+proj=utm +zone=9 +ellps=GRS80 +towgs84=0,0,0,0,0,0,0 +units=m +no_defs +type=crs';
    // EPSG:4326 - WGS84 Geographic
    const epsg4326 = '+proj=longlat +datum=WGS84 +no_defs +type=crs';
    
    // Proper UTM Zone 9N to WGS84 conversion function
    function convertUTMtoWGS84(x, y) {
        // UTM Zone 9N parameters for NAD83(CSRS)
        const k0 = 0.9996; // Scale factor
        const E0 = 500000; // False easting
        const N0 = 0; // False northing for northern hemisphere
        const a = 6378137.0; // Semi-major axis (GRS80)
        const f = 1/298.257222101; // Flattening (GRS80)
        const e2 = 2*f - f*f; // First eccentricity squared
        
        // Central meridian for UTM Zone 9N
        const lambda0 = -129 * Math.PI / 180; // -129 degrees in radians
        
        // Remove false easting and northing
        const x_rel = x - E0;
        const y_rel = y - N0;
        
        // Calculate meridional arc
        const M = y_rel / k0;
        
        // Calculate footprint latitude (iterative)
        const e1 = (1 - Math.sqrt(1 - e2)) / (1 + Math.sqrt(1 - e2));
        const mu = M / (a * (1 - e2/4 - 3*e2*e2/64 - 5*e2*e2*e2/256));
        
        const phi1 = mu + (3*e1/2 - 27*e1*e1*e1/32) * Math.sin(2*mu) +
                         (21*e1*e1/16 - 55*e1*e1*e1*e1/32) * Math.sin(4*mu) +
                         (151*e1*e1*e1/96) * Math.sin(6*mu);
        
        // Calculate parameters for final conversion
        const C1 = e2 * Math.cos(phi1) * Math.cos(phi1) / (1 - e2);
        const T1 = Math.tan(phi1) * Math.tan(phi1);
        const N1 = a / Math.sqrt(1 - e2 * Math.sin(phi1) * Math.sin(phi1));
        const R1 = a * (1 - e2) / Math.pow(1 - e2 * Math.sin(phi1) * Math.sin(phi1), 1.5);
        const D = x_rel / (N1 * k0);
        
        // Calculate latitude
        const lat_rad = phi1 - (N1 * Math.tan(phi1) / R1) * 
                       (D*D/2 - (5 + 3*T1 + 10*C1 - 4*C1*C1 - 9*e2) * D*D*D*D/24 +
                        (61 + 90*T1 + 298*C1 + 45*T1*T1 - 252*e2 - 3*C1*C1) * D*D*D*D*D*D/720);
        
        // Calculate longitude
        const lng_rad = lambda0 + (D - (1 + 2*T1 + C1) * D*D*D/6 +
                                  (5 - 2*C1 + 28*T1 - 3*C1*C1 + 8*e2 + 24*T1*T1) * D*D*D*D*D/120) / Math.cos(phi1);
        
        // Convert to degrees
        const lat = lat_rad * 180 / Math.PI;
        const lng = lng_rad * 180 / Math.PI;
        
        return { lat, lng };
    }
    
    // Function to format KP values in pipeline format (e.g., 26410 -> 26+410)
    function formatKP(kpValue) {
        const kp = Math.round(parseFloat(kpValue));
        if (isNaN(kp)) return '0+000';
        
        // KP values are in meters, so we need to convert to km+meters format
        const kilometers = Math.floor(kp / 1000);
        const meters = kp % 1000;
        
        // Pad the meters with leading zeros to make it 3 digits
        const paddedMeters = meters.toString().padStart(3, '0');
        
        return `${kilometers}+${paddedMeters}`;
    }

    function populateDropdown(element, options) {
        console.log('Populating dropdown with options:', options);
        element.innerHTML = '';
        
        // Add a default "Select..." option
        const defaultOpt = document.createElement('option');
        defaultOpt.value = '';
        defaultOpt.textContent = 'Select...';
        element.appendChild(defaultOpt);
        
        options.forEach(option => {
            const opt = document.createElement('option');
            opt.value = option;
            opt.textContent = option;
            element.appendChild(opt);
        });
        
        // Auto-select the first option if there's only one
        if (options.length === 1) {
            element.value = options[0];
        }
        
        console.log('Dropdown populated. Current value:', element.value);
    }
    
    function populateSpreadDropdown(spreadOptions) {
        console.log('Populating spread dropdown with options:', spreadOptions);
        spreadNo.innerHTML = '';
        
        // Add the default "Select (defaults to all)" option
        const defaultOpt = document.createElement('option');
        defaultOpt.value = '';
        defaultOpt.textContent = 'Select (defaults to all)';
        spreadNo.appendChild(defaultOpt);
        
        // Sort spread options numerically and add them
        const sortedSpreads = spreadOptions.sort((a, b) => {
            const getSpreadNumber = (spread) => {
                const match = spread.match(/Spread (\d+)/);
                return match ? parseInt(match[1]) : 0;
            };
            return getSpreadNumber(a) - getSpreadNumber(b);
        });
        
        sortedSpreads.forEach(option => {
            const opt = document.createElement('option');
            opt.value = option;
            opt.textContent = option;
            spreadNo.appendChild(opt);
        });
        
        console.log('Spread dropdown populated. Current value:', spreadNo.value);
    }

    function updateControls() {
        const selectedRoute = routeSelection.value;
        const selectedSpread = spreadNo.value;
        
        console.log(`🔄 Updating controls for route: ${selectedRoute}, spread: ${selectedSpread || 'All'}`);
        
        // Update KML centerline visibility when route changes
        updateKmlCenterlineVisibility();
        
        // Only proceed if a route is selected
        if (!selectedRoute) {
            console.log('No route selected, skipping control updates');
            return;
        }
        
        // Filter by route first - this gives us route-specific data
        let filteredData = allData.filter(row => row.Route_Option === selectedRoute);
        console.log(`Found ${filteredData.length} data points for ${selectedRoute}`);
        
        // Update spread options based on selected route
        const spreadOptions = [...new Set(filteredData.map(row => row.Spread_No))].filter(s => s);
        populateSpreadDropdown(spreadOptions);
        
        // Calculate route-specific KP range with spread-specific filtering
        let dataForKpRange = filteredData; // Start with all route data
        let kpRangeDescription = `${selectedRoute} (All Spreads)`;
        
        if (selectedSpread) {
            // Filter by the specific spread for KP range calculation
            dataForKpRange = filteredData.filter(row => row.Spread_No === selectedSpread);
            kpRangeDescription = `${selectedRoute} / ${selectedSpread}`;
            console.log(`Filtered to ${dataForKpRange.length} data points for ${kpRangeDescription}`);
        } else {
            console.log(`Using all ${dataForKpRange.length} data points for ${selectedRoute} KP range`);
        }
        
        // Update KP range sliders based on route-specific data
        const kpValues = dataForKpRange.map(row => parseFloat(row.KP)).filter(kp => !isNaN(kp));
        if (kpValues.length > 0) {
            const minKp = Math.floor(Math.min(...kpValues) / 10) * 10; // Round down to nearest 10
            const maxKp = Math.ceil(Math.max(...kpValues) / 10) * 10;  // Round up to nearest 10
            
            console.log(`📊 ${kpRangeDescription} KP Range: ${formatKP(minKp)} to ${formatKP(maxKp)} (${kpValues.length} data points)`);
            
            // Update the min/max attributes of the sliders
            kpStartSlider.min = minKp;
            kpStartSlider.max = maxKp;
            kpEndSlider.min = minKp;
            kpEndSlider.max = maxKp;
            
            // Always set to FULL route range when route changes (or spread changes)
            kpStartSlider.value = minKp;
            kpEndSlider.value = maxKp;
            
            // Update slider display
            updateSliderDisplay();
            
            console.log(`✅ Updated KP sliders for ${kpRangeDescription}: ${formatKP(minKp)} to ${formatKP(maxKp)}`);
        } else {
            console.warn(`❌ No valid KP values found for ${selectedRoute}`);
        }
        
        // Apply KP range filtering and update display
        updateDataDisplay();
    }
    
    function updateSliderDisplay() {
        let startVal = parseFloat(kpStartSlider.value);
        let endVal = parseFloat(kpEndSlider.value);
        
        // Ensure start <= end with proper validation
        let valuesChanged = false;
        if (startVal > endVal) {
            kpStartSlider.value = endVal;
            startVal = endVal;
            valuesChanged = true;
            console.log('🔧 Adjusted start slider to maintain start <= end constraint');
        }
        if (endVal < startVal) {
            kpEndSlider.value = startVal;
            endVal = startVal;
            valuesChanged = true;
            console.log('🔧 Adjusted end slider to maintain start <= end constraint');
        }
        
        // Update display values with KP formatting using corrected values
        kpStartValue.textContent = formatKP(startVal);
        kpEndValue.textContent = formatKP(endVal);
        
        // Update visualization KP labels
        updateVisualizationLabels();
        
        // Update dynamic length and area calculations
        updateDynamicSummary();
        
        // Update grid lines and markers
        updateGridLines();
        
        // Update the visual track between thumbs
        updateSliderTrack();
        
        // Log the final values for debugging
        console.log(`📊 Slider display updated: ${formatKP(startVal)} to ${formatKP(endVal)}${valuesChanged ? ' (values adjusted)' : ''}`);
    }
    
    function updateSliderTrack() {
        const slider = document.querySelector('.range-slider');
        const startVal = parseFloat(kpStartSlider.value);
        const endVal = parseFloat(kpEndSlider.value);
        const min = parseFloat(kpStartSlider.min);
        const max = parseFloat(kpStartSlider.max);
        
        const startPercent = ((startVal - min) / (max - min)) * 100;
        const endPercent = ((endVal - min) / (max - min)) * 100;
        
        slider.style.setProperty('--start', startPercent + '%');
        slider.style.setProperty('--end', endPercent + '%');
    }
    
    function updateVisualizationLabels() {
        const vizKpStart = document.getElementById('viz-kp-start');
        const vizKpEnd = document.getElementById('viz-kp-end');
        
        if (vizKpStart && vizKpEnd) {
            vizKpStart.textContent = formatKP(kpStartSlider.value);
            vizKpEnd.textContent = formatKP(kpEndSlider.value);
        }
    }
    
    function updateDynamicSummary() {
        if (!allData || allData.length === 0) {
            console.log('⚠️ No data available for dynamic summary');
            return;
        }
        
        const startKp = parseFloat(kpStartSlider.value);
        const endKp = parseFloat(kpEndSlider.value);
        
        console.log(`📊 Calculating summary for KP range: ${startKp} to ${endKp}`);
        console.log(`📊 Available data points: ${allData.length}`);
        console.log(`📊 Sample data point:`, allData[0]);
        
        const filteredData = allData.filter(row => {
            const kp = parseFloat(row.KP);
            return kp >= startKp && kp <= endKp;
        });
        
        console.log(`📊 Filtered data points in range: ${filteredData.length}`);
        
        // Calculate length (KP range in kilometers)
        const lengthKm = (endKp - startKp) / 1000;
        
        // Calculate total area (sum of area_hectares for the range)
        const totalAreaHa = filteredData.reduce((sum, row) => {
            const area = parseFloat(row.area_hectares) || parseFloat(row.Area_Ha) || 0;
            return sum + area;
        }, 0);
        
        console.log(`📊 Calculated: Length=${lengthKm.toFixed(1)}km, Area=${totalAreaHa.toFixed(1)}Ha`);
        
        // Update display elements
        const lengthDisplay = document.getElementById('length-display');
        const areaDisplay = document.getElementById('total-area-display');
        
        if (lengthDisplay) {
            lengthDisplay.textContent = lengthKm.toFixed(1);
            console.log(`✅ Updated length display: ${lengthKm.toFixed(1)}km`);
        } else {
            console.error('❌ Length display element not found');
        }
        
        if (areaDisplay) {
            areaDisplay.textContent = totalAreaHa.toFixed(1);
            console.log(`✅ Updated area display: ${totalAreaHa.toFixed(1)}Ha`);
        } else {
            console.error('❌ Area display element not found');
        }
        
        console.log(`📊 Dynamic summary updated: Length=${lengthKm.toFixed(1)}km, Area=${totalAreaHa.toFixed(1)}Ha (KP ${formatKP(startKp)} to ${formatKP(endKp)})`);
    }
    
    function updateHeaderSummary(filteredData) {
        console.log('🚨 updateHeaderSummary CALLED! Data rows:', filteredData ? filteredData.length : 0);
        console.log('🔢 Updating header summary with data:', filteredData ? filteredData.length : 0, 'rows');
        
        const selectedRoute = routeSelection.value;
        console.log('🔍 Selected route:', selectedRoute, 'Filtered data available:', filteredData ? filteredData.length : 0);
        
        if (filteredData && filteredData.length > 0) {
            console.log('📊 Using filtered data for calculations (respects KP range and spread)');
            updateHeaderSummaryWithData(filteredData, selectedRoute);
        } else {
            // Fallback to entire route if no filtered data
            const routeData = allData.filter(row => row.Route_Option === selectedRoute);
            console.log('📊 Fallback: Using entire route data:', routeData.length, 'total rows for', selectedRoute);
            
            if (routeData.length > 0) {
                updateHeaderSummaryWithData(routeData, selectedRoute);
            } else {
                console.log('❌ No data available for route:', selectedRoute);
                // Set all displays to '--'
                const lengthDisplay = document.getElementById('length-display');
                const totalAreaDisplay = document.getElementById('total-area-display');
                const totalCostDisplay = document.getElementById('total-cost-display');
                
                if (lengthDisplay) lengthDisplay.textContent = '--';
                if (totalAreaDisplay) totalAreaDisplay.textContent = '--';
                if (totalCostDisplay) totalCostDisplay.textContent = '--';
            }
        }
    }
    
    function updateHeaderSummaryWithData(routeData, routeName) {
        console.log('🔢 Processing data for route:', routeName, 'with', routeData.length, 'rows');
        
        if (routeData.length > 0) {
            // Debug: Show sample data and calculate totals
            console.log('📊 Sample route data row:', {
                KP: routeData[0].KP,
                Area_Ha: routeData[0].Area_Ha,
                Total_Est_Cost: routeData[0].Total_Est_Cost,
                Route_Option: routeData[0].Route_Option
            });
            
            // Calculate and show the actual totals we're getting
            const kpValues = routeData.map(row => parseFloat(row.KP)).filter(kp => !isNaN(kp));
            const areaValues = routeData.map(row => parseFloat(row.Area_Ha)).filter(area => !isNaN(area));
            const costValues = routeData.map(row => {
                let costStr = row.Total_Est_Cost;
                if (typeof costStr === 'string') {
                    costStr = costStr.replace(/"/g, '');
                }
                return parseFloat(costStr);
            }).filter(cost => !isNaN(cost));
            
            const minKP = Math.min(...kpValues);
            const maxKP = Math.max(...kpValues);
            const totalArea = areaValues.reduce((sum, area) => sum + area, 0);
            const totalCost = costValues.reduce((sum, cost) => sum + cost, 0);
            
            console.log('🔍 ACTUAL CALCULATED VALUES for', routeName, ':', {
                totalRows: routeData.length,
                minKP: minKP,
                maxKP: maxKP,
                lengthKm: ((maxKP - minKP) / 1000).toFixed(3),
                totalAreaHa: totalArea.toFixed(1),
                totalCostM: (totalCost / 1000000).toFixed(1),
                expectedLength: '59.930',
                expectedArea: '426.8',
                expectedCost: '325.9'
            });
            
            // Show first 10 and last 10 KP values to see the actual range
            const sortedKPs = kpValues.sort((a, b) => a - b);
            console.log('🔍 KP VALUES DETAIL:', {
                first10KPs: sortedKPs.slice(0, 10),
                last10KPs: sortedKPs.slice(-10),
                totalKPCount: sortedKPs.length,
                calculatedDifference: maxKP - minKP,
                shouldBe59930: 'If length should be 59.930, then max-min should be 59930'
            });
            
            // Update DOM elements with calculated values
            const lengthDisplay = document.getElementById('length-display');
            const totalAreaDisplay = document.getElementById('total-area-display');
            const totalCostDisplay = document.getElementById('total-cost-display');
            
            console.log('🔍 DOM Elements Check:', {
                lengthDisplay: !!lengthDisplay,
                totalAreaDisplay: !!totalAreaDisplay,
                totalCostDisplay: !!totalCostDisplay
            });
            
            if (lengthDisplay) {
                const lengthKm = (maxKP - minKP) / 1000;
                // Display length in kilometers (not KP format)
                lengthDisplay.textContent = lengthKm.toFixed(1);
                console.log('✅ Updated length display to:', `${lengthKm.toFixed(1)}km`);
            }
            
            if (totalAreaDisplay) {
                totalAreaDisplay.textContent = totalArea.toFixed(1);
                console.log('✅ Updated area display to:', totalArea.toFixed(1));
            }
            
            if (totalCostDisplay) {
                const costInMillions = totalCost / 1000000;
                totalCostDisplay.textContent = `$${costInMillions.toFixed(1)}`;
                console.log('✅ Updated cost display to:', `$${costInMillions.toFixed(1)}`);
            }
        } else {
            console.log('❌ No route data available for calculations');
        }
    }

    function updateDataSummary(filteredData) {
        const dataSummary = document.getElementById('data-summary');
        if (!dataSummary) {
            console.error('Data summary element not found!');
            return;
        }
        
        const selectedRoute = routeSelection.value || 'None Selected';
        const selectedSpread = spreadNo.value || 'All';
        const kpStart = formatKP(kpStartSlider.value);
        const kpEnd = formatKP(kpEndSlider.value);
        
        console.log('Updating data summary:', {
            selectedRoute,
            selectedSpread,
            kpStart,
            kpEnd,
            dataPoints: filteredData ? filteredData.length : 0
        });
        
        // Calculate wildlife occupancy averages and create bar graphs
        const wildlifeData = calculateWildlifeOccupancy(filteredData);
        
        dataSummary.innerHTML = `
            <div class="species-occupancy-header">
                <h5 style="margin: 0 0 10px 0; font-size: 12px; font-weight: bold; color: #003366;">Species Occupancy</h5>
            </div>
            <div class="wildlife-bar-container">
                <div class="wildlife-bar-item">
                    <div class="wildlife-label">Wolf</div>
                    <div class="wildlife-bar-wrapper">
                        <div class="wildlife-bar-bg">
                            <div class="wildlife-bar-fill" style="width: ${wildlifeData.wolf}%"></div>
                        </div>
                        <div class="wildlife-percentage">${wildlifeData.wolf}%</div>
                    </div>
                </div>
                
                <div class="wildlife-bar-item">
                    <div class="wildlife-label">Moose</div>
                    <div class="wildlife-bar-wrapper">
                        <div class="wildlife-bar-bg">
                            <div class="wildlife-bar-fill" style="width: ${wildlifeData.moose}%"></div>
                        </div>
                        <div class="wildlife-percentage">${wildlifeData.moose}%</div>
                    </div>
                </div>
                
                <div class="wildlife-bar-item">
                    <div class="wildlife-label">Caribou</div>
                    <div class="wildlife-bar-wrapper">
                        <div class="wildlife-bar-bg">
                            <div class="wildlife-bar-fill" style="width: ${wildlifeData.caribou}%"></div>
                        </div>
                        <div class="wildlife-percentage">${wildlifeData.caribou}%</div>
                    </div>
                </div>
                
                <div class="wildlife-bar-item">
                    <div class="wildlife-label">Grizzly Bear</div>
                    <div class="wildlife-bar-wrapper">
                        <div class="wildlife-bar-bg">
                            <div class="wildlife-bar-fill" style="width: ${wildlifeData.grizzlyBear}%"></div>
                        </div>
                        <div class="wildlife-percentage">${wildlifeData.grizzlyBear}%</div>
                    </div>
                </div>
                
                <div class="wildlife-bar-item">
                    <div class="wildlife-label">Barn Swallow</div>
                    <div class="wildlife-bar-wrapper">
                        <div class="wildlife-bar-bg">
                            <div class="wildlife-bar-fill" style="width: ${wildlifeData.barnSwallow}%"></div>
                        </div>
                        <div class="wildlife-percentage">${wildlifeData.barnSwallow}%</div>
                    </div>
                </div>
                
                <div class="wildlife-bar-item">
                    <div class="wildlife-label">Warbler</div>
                    <div class="wildlife-bar-wrapper">
                        <div class="wildlife-bar-bg">
                            <div class="wildlife-bar-fill" style="width: ${wildlifeData.warbler}%"></div>
                        </div>
                        <div class="wildlife-percentage">${wildlifeData.warbler}%</div>
                    </div>
                </div>
            </div>
            
            <div class="steelhead-graph-container">
                <h5 class="steelhead-title">Steelhead Receptors</h5>
                <div class="steelhead-graph" id="steelhead-graph">
                    ${createSteelheadGraph(filteredData)}
                </div>
            </div>
        `;
        
        // Update header summary boxes
        updateHeaderSummary(filteredData);
        
        // Update the terrain compass
        updateTerrainCompass(filteredData);
    }
    
    function calculateWildlifeOccupancy(filteredData) {
        if (!filteredData || filteredData.length === 0) {
            return {
                wolf: 0,
                moose: 0,
                caribou: 0,
                grizzlyBear: 0,
                barnSwallow: 0,
                warbler: 0
            };
        }
        
        console.log('🐺 Calculating wildlife occupancy for', filteredData.length, 'data points');
        
        // Calculate averages for each species (convert from 0-1 to 0-100%)
        const wolfValues = filteredData.map(row => parseFloat(row.Wolf_Occ)).filter(val => !isNaN(val));
        const mooseValues = filteredData.map(row => parseFloat(row.Moose_Occu)).filter(val => !isNaN(val));
        const caribouValues = filteredData.map(row => parseFloat(row.Caribou_Occupan)).filter(val => !isNaN(val));
        const grizzlyValues = filteredData.map(row => parseFloat(row.Grizz_Bear_Occupancy)).filter(val => !isNaN(val));
        const barnSwallowValues = filteredData.map(row => parseFloat(row.barn_swall_occupancy)).filter(val => !isNaN(val));
        const warblerValues = filteredData.map(row => parseFloat(row.Warbler_Occupancy)).filter(val => !isNaN(val));
        
        const calculateAverage = (values) => {
            if (values.length === 0) return 0;
            const sum = values.reduce((acc, val) => acc + val, 0);
            return Math.round((sum / values.length) * 100); // Convert to percentage and round
        };
        
        const results = {
            wolf: calculateAverage(wolfValues),
            moose: calculateAverage(mooseValues),
            caribou: calculateAverage(caribouValues),
            grizzlyBear: calculateAverage(grizzlyValues),
            barnSwallow: calculateAverage(barnSwallowValues),
            warbler: calculateAverage(warblerValues)
        };
        
        console.log('🐺 Wildlife occupancy percentages:', results);
        return results;
    }
    
    function createSteelheadGraph(filteredData) {
        if (!filteredData || filteredData.length === 0) {
            return '<div class="steelhead-no-data">No data available</div>';
        }
        
        console.log('🐟 Creating Steelhead Receptors graph for', filteredData.length, 'data points');
        
        // Extract Barrier_Pr values, treating empty/null as 0
        const barrierValues = filteredData.map(row => {
            const val = row.Barrier_Pr;
            if (val === null || val === undefined || val === '' || isNaN(parseFloat(val))) {
                return 0;
            }
            return parseFloat(val);
        });
        
        // Extract KP values for labeling
        const kpValues = filteredData.map(row => {
            const kp = parseFloat(row.KP);
            return isNaN(kp) ? 0 : kp;
        });
        
        console.log('🐟 Barrier_Pr values:', barrierValues.slice(0, 10), '... (showing first 10)');
        console.log('🐟 KP values:', kpValues.slice(0, 10), '... (showing first 10)');
        
        // Create SVG line graph - stretch to fill full width
        const width = 340; // Increased width to fill container
        const height = 120; // Increased height for KP labels
        const margin = { top: 10, right: 15, bottom: 35, left: 35 }; // More bottom margin for KP labels
        const graphWidth = width - margin.left - margin.right;
        const graphHeight = height - margin.top - margin.bottom;
        
        // Find min and max values for scaling - use fixed scale if range is too small
        const minValue = Math.min(...barrierValues);
        const maxValue = Math.max(...barrierValues);
        
        // Use a more reasonable scale - ensure we have at least a range of 2
        const actualRange = maxValue - minValue;
        let scaleMin = minValue;
        let scaleMax = maxValue;
        
        if (actualRange < 2) {
            // If range is very small, expand it for better visibility
            const center = (minValue + maxValue) / 2;
            scaleMin = Math.max(0, center - 1);
            scaleMax = center + 1;
        }
        
        const valueRange = scaleMax - scaleMin;
        
        console.log('🐟 Original range:', minValue, 'to', maxValue, 'Scale range:', scaleMin, 'to', scaleMax);
        
        // Create points for the line using the adjusted scale
        const points = barrierValues.map((value, index) => {
            const x = (index / (barrierValues.length - 1)) * graphWidth;
            const y = graphHeight - ((value - scaleMin) / valueRange) * graphHeight;
            return `${x + margin.left},${y + margin.top}`;
        }).join(' ');
        
        return `
            <svg width="${width}" height="${height}" class="steelhead-svg">
                <!-- Y-axis -->
                <line x1="${margin.left}" y1="${margin.top}" 
                      x2="${margin.left}" y2="${height - margin.bottom}" 
                      stroke="#666" stroke-width="1"/>
                
                <!-- X-axis -->
                <line x1="${margin.left}" y1="${height - margin.bottom}" 
                      x2="${width - margin.right}" y2="${height - margin.bottom}" 
                      stroke="#666" stroke-width="1"/>
                
                <!-- Y-axis labels -->
                <text x="5" y="${margin.top + 5}" font-size="10" fill="#666">High</text>
                <text x="5" y="${height - margin.bottom - 5}" font-size="10" fill="#666">Low</text>
                
                <!-- Line graph -->
                <polyline points="${points}" 
                         fill="none" 
                         stroke="#2196F3" 
                         stroke-width="2"/>
                
                <!-- Data points -->
                ${barrierValues.map((value, index) => {
                    const x = (index / (barrierValues.length - 1)) * graphWidth + margin.left;
                    const y = graphHeight - ((value - scaleMin) / valueRange) * graphHeight + margin.top;
                    return `<circle cx="${x}" cy="${y}" r="2" fill="#2196F3"/>`;
                }).join('')}
                
                <!-- KP Labels (show every 10th point or key points) -->
                ${kpValues.map((kp, index) => {
                    // Show labels for every 10th point or if it's the first/last point
                    if (index % Math.max(1, Math.floor(kpValues.length / 8)) === 0 || index === 0 || index === kpValues.length - 1) {
                        const x = (index / (barrierValues.length - 1)) * graphWidth + margin.left;
                        const labelY = height - margin.bottom + 15;
                        const formattedKP = (kp / 1000).toFixed(1) + 'k'; // Convert to km format
                        return `<text x="${x}" y="${labelY}" font-size="8" fill="#666" text-anchor="middle">${formattedKP}</text>`;
                    }
                    return '';
                }).join('')}
            </svg>
        `;
    }
    
    function updateDataDisplay() {
        const selectedRoute = routeSelection.value;
        const selectedSpread = spreadNo.value;
        const kpStart = parseFloat(kpStartSlider.value);
        const kpEnd = parseFloat(kpEndSlider.value);
        
        // Debug: Show filtering criteria
        console.log('🔍 Filtering criteria:', {
            selectedRoute,
            selectedSpread,
            kpStart,
            kpEnd,
            totalDataRows: allData.length,
            kpRangeKm: ((kpEnd - kpStart) / 1000).toFixed(2) + 'km'
        });
        
        // Filter data by all criteria
        let filteredData = allData.filter(row => {
            const matchesRoute = row.Route_Option === selectedRoute;
            const matchesSpread = !selectedSpread || row.Spread_No === selectedSpread;
            const kp = parseFloat(row.KP);
            const matchesKpRange = !isNaN(kp) && kp >= kpStart && kp <= kpEnd;
            
            return matchesRoute && matchesSpread && matchesKpRange;
        });
        
        // Debug: Show filtering results
        console.log('📊 Filtering results:', {
            beforeFiltering: allData.length,
            afterFiltering: filteredData.length,
            reductionRatio: `${((allData.length - filteredData.length) / allData.length * 100).toFixed(1)}% filtered out`
        });
        
        // Debug: Show what routes are actually available
        if (selectedRoute === 'Option 1') {
            const option1Data = allData.filter(row => row.Route_Option === 'Option 1');
            console.log('🔍 Option 1 debug:', {
                totalOption1Rows: option1Data.length,
                sampleRouteValues: allData.slice(0, 5).map(row => row.Route_Option),
                filteredAfterKP: filteredData.length
            });
            
            if (option1Data.length > 0) {
                const kpValues = option1Data.map(row => parseFloat(row.KP)).filter(kp => !isNaN(kp));
                const areas = option1Data.map(row => parseFloat(row.Area_Ha)).filter(a => !isNaN(a));
                const costs = option1Data.map(row => {
                    let costStr = row.Total_Est_Cost;
                    if (typeof costStr === 'string') {
                        costStr = costStr.replace(/"/g, '');
                    }
                    return parseFloat(costStr);
                }).filter(c => !isNaN(c));
                
                console.log('🔍 Option 1 totals (all data, no KP filter):', {
                    minKP: Math.min(...kpValues),
                    maxKP: Math.max(...kpValues),
                    length: (Math.max(...kpValues) - Math.min(...kpValues)) / 1000,
                    totalArea: areas.reduce((sum, a) => sum + a, 0).toFixed(1),
                    totalCost: (costs.reduce((sum, c) => sum + c, 0) / 1000000).toFixed(1)
                });
            }
        }
        
        console.log(`Filtered data: ${filteredData.length} rows (Route: ${selectedRoute}, Spread: ${selectedSpread || 'All'}, KP: ${formatKP(kpStart)}-${formatKP(kpEnd)})`);
        
        // Update the data summary panel
        updateDataSummary(filteredData);
        
        // Update the pipeline map
        updatePipelineMap(filteredData);
        
        // Update the terrain profile
        updateTerrainProfile(filteredData);
        
        // Update soil classification banner
        updateSoilClassificationBanner(filteredData);
        
        // Update forestry features
        updateCanopyHeightProfile(filteredData);
        updateForestryTypeBanner(filteredData);
        
        // Update construction type banner
        updateConstructionTypeBanner(filteredData);
        
        // Dynamic text boxes are updated by updateHeaderSummary function
        
        console.log('✅ Data visualization updated successfully');
    }
    
    function updateTerrainProfile(filteredData) {
        console.log('🏔️ Updating terrain profile with', filteredData.length, 'data points');
        
        // Debug: Check KP range of filtered data
        if (filteredData.length > 0) {
            const kpValues = filteredData.map(row => parseFloat(row.KP)).filter(kp => !isNaN(kp));
            const minKP = Math.min(...kpValues);
            const maxKP = Math.max(...kpValues);
            console.log('📏 Filtered data KP range:', {
                minKP: formatKP(minKP),
                maxKP: formatKP(maxKP),
                rangeKm: ((maxKP - minKP) / 1000).toFixed(2) + 'km',
                expectedPoints: Math.round((maxKP - minKP) / 10),
                actualPoints: filteredData.length
            });
        }
        
        const elevationAxis = document.getElementById('elevation-axis');
        const terrainSvg = document.getElementById('terrain-svg');
        const terrainPath = document.getElementById('terrain-path');
        const terrainLine = document.getElementById('terrain-line');
        
        if (!elevationAxis || !terrainSvg || !terrainPath || !terrainLine) {
            console.error('❌ Terrain profile elements not found');
            return;
        }
        
        // Clear previous content
        elevationAxis.innerHTML = '';
        
        if (!filteredData || filteredData.length === 0) {
            // Show no data message
            elevationAxis.innerHTML = '<div class="terrain-no-data">No elevation data available</div>';
            terrainPath.setAttribute('d', '');
            terrainLine.setAttribute('d', '');
            
            // Hide baseline when no data
            const terrainBaseline = document.getElementById('terrain-baseline');
            if (terrainBaseline) {
                terrainBaseline.style.display = 'none';
            }
            return;
        }
        
        // Debug: Check what elevation data is available
        console.log('🔍 Sample filtered data points:', filteredData.slice(0, 5).map(row => ({
            KP: row.KP,
            elevation_m: row.elevation_m,
            Route_Option: row.Route_Option
        })));
        
        // Extract and sort elevation data by KP
        const elevationData = filteredData
            .map(row => ({
                kp: parseFloat(row.KP),
                elevation: parseFloat(row.elevation_m), // Updated to use PostgreSQL field
                hasElevation: row.elevation_m !== null && row.elevation_m !== undefined
            }))
            .filter(point => !isNaN(point.kp) && !isNaN(point.elevation))
            .sort((a, b) => a.kp - b.kp);
        
        // Debug: Show elevation data extraction results
        const totalPoints = filteredData.length;
        const pointsWithElevation = filteredData.filter(row => row.elevation_m !== null && row.elevation_m !== undefined).length;
        const validElevationPoints = elevationData.length;
        
        console.log('📊 Elevation data analysis:', {
            totalFilteredPoints: totalPoints,
            pointsWithElevationData: pointsWithElevation,
            validElevationPoints: validElevationPoints,
            dataGapRatio: `${((totalPoints - pointsWithElevation) / totalPoints * 100).toFixed(1)}% missing`
        });
        
        if (elevationData.length === 0) {
            elevationAxis.innerHTML = '<div class="terrain-no-data">No valid elevation data</div>';
            terrainPath.setAttribute('d', '');
            terrainLine.setAttribute('d', '');
            return;
        }
        
        // Calculate elevation range for scaling
        const minElevation = Math.min(...elevationData.map(p => p.elevation));
        const maxElevation = Math.max(...elevationData.map(p => p.elevation));
        const elevationRange = maxElevation - minElevation;
        
        console.log(`📊 Processing ${elevationData.length} elevation points`);
        console.log('KP range:', elevationData[0].kp, 'to', elevationData[elevationData.length - 1].kp);
        console.log('Elevation range:', minElevation, 'to', maxElevation, '(range:', elevationRange, 'm)');
        
        // Add padding only to the top to avoid white space at bottom
        // Use the actual minimum elevation as the baseline
        const topPadding = elevationRange * 0.05; // Reduced padding, only at top
        const displayMinElevation = minElevation; // Use actual minimum - no bottom padding
        const displayMaxElevation = maxElevation + topPadding;
        const displayRange = displayMaxElevation - displayMinElevation;
        
        // Create elevation axis labels
        createElevationAxis(displayMinElevation, displayMaxElevation);
        
        // Get SVG dimensions
        const svgRect = terrainSvg.getBoundingClientRect();
        const svgWidth = svgRect.width || 400; // fallback width
        const svgHeight = 160; // Updated to match new SVG height
        
        // Create the terrain profile path
        // Use the actual elevation range for path creation to eliminate white space
        const pathData = createTerrainPath(elevationData, svgWidth, svgHeight, minElevation, elevationRange);
        
        // Update the SVG paths
        terrainPath.setAttribute('d', pathData.fillPath);
        terrainLine.setAttribute('d', pathData.linePath);
        
        // Update the baseline to show the minimum elevation level (bottom of chart)
        const terrainBaseline = document.getElementById('terrain-baseline');
        if (terrainBaseline) {
            const baselineY = svgHeight - 1; // Just above the bottom edge for visibility
            terrainBaseline.setAttribute('y1', baselineY);
            terrainBaseline.setAttribute('y2', baselineY);
            terrainBaseline.setAttribute('x2', svgWidth);
            terrainBaseline.style.display = 'block'; // Make sure it's visible
        }
        
        console.log('✅ Terrain profile updated successfully');
    }
    
    function createElevationAxis(minElevation, maxElevation) {
        const elevationAxis = document.getElementById('elevation-axis');
        const range = maxElevation - minElevation;
        
        // Calculate appropriate interval for axis labels
        let interval;
        if (range <= 10) interval = 2;
        else if (range <= 50) interval = 10;
        else if (range <= 100) interval = 20;
        else if (range <= 200) interval = 50;
        else if (range <= 500) interval = 100;
        else interval = 200;
        
        // Create axis labels - ensure we include the actual minimum elevation
        const labels = [];
        
        // Always include the actual minimum elevation as the first label
        labels.push(Math.round(minElevation));
        
        // Then add interval-based labels above the minimum
        const startElevation = Math.ceil(minElevation / interval) * interval;
        for (let elevation = startElevation; elevation <= maxElevation; elevation += interval) {
            const roundedElevation = Math.round(elevation);
            // Avoid duplicate labels
            if (roundedElevation !== Math.round(minElevation)) {
                labels.push(roundedElevation);
            }
        }
        
        // Add labels to axis (reverse order since SVG coordinates are top-down)
        labels.reverse().forEach(elevation => {
            const label = document.createElement('div');
            label.className = 'elevation-label';
            label.textContent = `${elevation}m`;
            elevationAxis.appendChild(label);
        });
        
        console.log('📏 Created elevation axis with labels:', labels.reverse());
    }
    
    function createTerrainPath(elevationData, svgWidth, svgHeight, minElevation, elevationRange) {
        const kpRange = elevationData[elevationData.length - 1].kp - elevationData[0].kp;
        
        // Create path points
        const points = elevationData.map((point, index) => {
            const x = (point.kp - elevationData[0].kp) / kpRange * svgWidth;
            const y = svgHeight - ((point.elevation - minElevation) / elevationRange * svgHeight);
            return { x, y, elevation: point.elevation, kp: point.kp };
        });
        
        if (points.length === 0) return { fillPath: '', linePath: '' };
        
        // Create the line path (just the elevation line)
        let linePath = `M ${points[0].x} ${points[0].y}`;
        for (let i = 1; i < points.length; i++) {
            linePath += ` L ${points[i].x} ${points[i].y}`;
        }
        
        // Create the fill path (area under the curve)
        let fillPath = `M ${points[0].x} ${svgHeight}`; // Start at bottom
        fillPath += ` L ${points[0].x} ${points[0].y}`; // Go to first point
        
        for (let i = 1; i < points.length; i++) {
            fillPath += ` L ${points[i].x} ${points[i].y}`;
        }
        
        fillPath += ` L ${points[points.length - 1].x} ${svgHeight}`; // Go to bottom
        fillPath += ' Z'; // Close path
        
        console.log(`🎨 Created terrain path with ${points.length} points`);
        
        return { fillPath, linePath };
    }
    
    function updateCanopyHeightProfile(filteredData) {
        console.log('🌲 Updating canopy height profile with', filteredData.length, 'data points');
        
        const canopyProfileContainer = document.getElementById('canopy-profile-container');
        
        if (!canopyProfileContainer) {
            console.error('❌ Canopy profile container not found');
            return;
        }
        
        if (!filteredData || filteredData.length === 0) {
            canopyProfileContainer.innerHTML = '<div class="canopy-profile-no-data">No canopy data available</div>';
            return;
        }
        
        // Extract and sort canopy height data by KP
        const canopyData = filteredData
            .map(row => ({
                kp: parseFloat(row.KP),
                height: parseFloat(row.Canopy_Height)
            }))
            .filter(item => !isNaN(item.kp) && !isNaN(item.height))
            .sort((a, b) => a.kp - b.kp);
        
        if (canopyData.length === 0) {
            canopyProfileContainer.innerHTML = '<div class="canopy-profile-no-data">No valid canopy height data</div>';
            return;
        }
        
        console.log(`📊 Processing ${canopyData.length} canopy height data points`);
        
        // Calculate height range for scaling
        const heights = canopyData.map(d => d.height);
        const minHeight = Math.min(...heights);
        const maxHeight = Math.max(...heights);
        const heightRange = maxHeight - minHeight;
        
        console.log(`🌲 Canopy height range: ${minHeight.toFixed(1)}m - ${maxHeight.toFixed(1)}m`);
        
        // Create SVG for canopy profile
        const svgWidth = canopyProfileContainer.offsetWidth || 800;
        const svgHeight = 110; // Increased height to accommodate top labels
        const margin = { top: 15, right: 10, bottom: 10, left: 40 }; // Increased top margin
        const chartWidth = svgWidth - margin.left - margin.right;
        const chartHeight = svgHeight - margin.top - margin.bottom;
        
        // Create SVG element
        canopyProfileContainer.innerHTML = `
            <svg width="100%" height="${svgHeight}" viewBox="0 0 ${svgWidth} ${svgHeight}">
                <defs>
                    <linearGradient id="canopyGradient" x1="0%" y1="0%" x2="0%" y2="100%">
                        <stop offset="0%" style="stop-color:#228B22;stop-opacity:0.8" />
                        <stop offset="100%" style="stop-color:#32CD32;stop-opacity:0.4" />
                    </linearGradient>
                </defs>
                <g id="canopy-axis" transform="translate(0, 0)"></g>
                <g id="canopy-chart" transform="translate(${margin.left}, ${margin.top})">
                    <path id="canopy-fill" fill="url(#canopyGradient)" stroke="none"></path>
                    <path id="canopy-line" fill="none" stroke="#228B22" stroke-width="2"></path>
                </g>
            </svg>
        `;
        
        // Create height axis
        const axisContainer = canopyProfileContainer.querySelector('#canopy-axis');
        const axisInterval = heightRange > 50 ? 10 : heightRange > 20 ? 5 : 2;
        const minAxisHeight = Math.floor(minHeight / axisInterval) * axisInterval;
        const maxAxisHeight = Math.ceil(maxHeight / axisInterval) * axisInterval;
        
        for (let height = minAxisHeight; height <= maxAxisHeight; height += axisInterval) {
            const y = margin.top + chartHeight - ((height - minHeight) / heightRange) * chartHeight;
            axisContainer.innerHTML += `
                <text x="28" y="${y + 4}" text-anchor="end" font-size="10" fill="#666">${height}m</text>
                <line x1="32" y1="${y}" x2="${margin.left}" y2="${y}" stroke="#ddd" stroke-width="1"></line>
            `;
        }
        
        // Create canopy profile path
        const canopyPaths = createCanopyPath(canopyData, chartWidth, chartHeight, minHeight, heightRange);
        
        // Update SVG paths
        const canopyFill = canopyProfileContainer.querySelector('#canopy-fill');
        const canopyLine = canopyProfileContainer.querySelector('#canopy-line');
        
        if (canopyFill && canopyLine) {
            canopyFill.setAttribute('d', canopyPaths.fillPath);
            canopyLine.setAttribute('d', canopyPaths.linePath);
        }
        
        console.log('✅ Canopy height profile updated successfully');
    }
    
    function createCanopyPath(canopyData, chartWidth, chartHeight, minHeight, heightRange) {
        const points = canopyData.map((item, index) => ({
            x: (index / (canopyData.length - 1)) * chartWidth,
            y: chartHeight - ((item.height - minHeight) / heightRange) * chartHeight
        }));
        
        // Create the line path
        let linePath = `M ${points[0].x} ${points[0].y}`;
        for (let i = 1; i < points.length; i++) {
            linePath += ` L ${points[i].x} ${points[i].y}`;
        }
        
        // Create the fill path (area under the curve)
        let fillPath = `M ${points[0].x} ${chartHeight}`; // Start at bottom
        fillPath += ` L ${points[0].x} ${points[0].y}`; // Go to first point
        
        for (let i = 1; i < points.length; i++) {
            fillPath += ` L ${points[i].x} ${points[i].y}`;
        }
        
        fillPath += ` L ${points[points.length - 1].x} ${chartHeight}`; // Go to bottom
        fillPath += ' Z'; // Close path
        
        console.log(`🌲 Created canopy path with ${points.length} points`);
        
        return { fillPath, linePath };
    }
    
    function updateSoilClassificationBanner(filteredData) {
        console.log('🏗️ Updating soil classification banner with', filteredData.length, 'data points');
        
        const soilBannerContainer = document.getElementById('soil-banner-container');
        if (!soilBannerContainer) {
            console.error('❌ Soil banner container not found');
            return;
        }
        
        if (!filteredData || filteredData.length === 0) {
            soilBannerContainer.innerHTML = '<div class="soil-banner-no-data">No soil data available</div>';
            return;
        }
        
        // Extract soil classification data and sort by KP
        const soilData = filteredData
            .map(row => ({
                kp: parseFloat(row.KP),
                soilType: row['Soil Classification'] || 'Unknown',
                slope: parseFloat(row['Slope']) || 0
            }))
            .filter(point => !isNaN(point.kp))
            .sort((a, b) => a.kp - b.kp);
        
        if (soilData.length === 0) {
            soilBannerContainer.innerHTML = '<div class="soil-banner-no-data">No valid soil data</div>';
            return;
        }
        
        console.log(`📊 Processing ${soilData.length} soil classification points`);
        
        // Group consecutive soil types and calculate their proportions
        const soilSegments = groupConsecutiveSoilTypes(soilData);
        
        // Apply intelligent text filtering to prevent overlaps
        const segmentsWithSmartText = applyIntelligentTextFiltering(soilSegments, soilData.length);
        
        // Create the banner segments
        let bannerHTML = '';
        segmentsWithSmartText.forEach(segment => {
            const widthPercent = (segment.count / soilData.length) * 100;
            const soilClass = getSoilClass(segment.soilType);
            
            // Format KP values
            const formatKP = (kp) => {
                const kpMajor = Math.floor(kp / 1000);
                const kpMinor = Math.round(kp % 1000);
                return `${kpMajor}+${kpMinor.toString().padStart(3, '0')}`;
            };
            
            // Create compact tooltip format for soil type
            const tooltip = `${segment.soilType} | ${formatKP(segment.startKP)} to ${formatKP(segment.endKP)} | Slope: ${segment.startSlope.toFixed(1)}°`;
            
            bannerHTML += `
                <div class="soil-segment ${soilClass}" 
                     style="width: ${widthPercent}%"
                     title="${tooltip}">
                    ${segment.displayText}
                </div>
            `;
        });
        
        soilBannerContainer.innerHTML = bannerHTML;
        
        console.log('✅ Soil classification banner updated successfully');
        console.log('Soil segments:', soilSegments.map(s => `${s.soilType}: ${s.count} points`));
    }
    
    function groupConsecutiveSoilTypes(soilData) {
        if (soilData.length === 0) return [];
        
        const segments = [];
        let currentSegment = {
            soilType: soilData[0].soilType,
            startKP: soilData[0].kp,
            startSlope: soilData[0].slope,
            count: 1,
            startIndex: 0
        };
        
        for (let i = 1; i < soilData.length; i++) {
            if (soilData[i].soilType === currentSegment.soilType) {
                currentSegment.count++;
            } else {
                // End current segment
                currentSegment.endKP = soilData[i - 1].kp;
                currentSegment.endSlope = soilData[i - 1].slope;
                segments.push(currentSegment);
                
                // Start new segment
                currentSegment = {
                    soilType: soilData[i].soilType,
                    startKP: soilData[i].kp,
                    startSlope: soilData[i].slope,
                    count: 1,
                    startIndex: i
                };
            }
        }
        
        // Add the last segment
        currentSegment.endKP = soilData[soilData.length - 1].kp;
        currentSegment.endSlope = soilData[soilData.length - 1].slope;
        segments.push(currentSegment);
        
        return segments;
    }
    
    function applyIntelligentTextFiltering(segments, totalDataPoints) {
        // Calculate width percentages and sort by dominance (largest segments first)
        const segmentsWithWidth = segments.map(segment => ({
            ...segment,
            widthPercent: (segment.count / totalDataPoints) * 100,
            displayText: '' // Initialize as empty
        }));
        
        // Sort by width (dominance) descending
        const sortedByDominance = [...segmentsWithWidth].sort((a, b) => b.widthPercent - a.widthPercent);
        
        // Define minimum width thresholds for text display
        const MIN_WIDTH_FOR_FULL_TEXT = 8; // 8% minimum for full soil type name
        const MIN_WIDTH_FOR_ABBREVIATED = 4; // 4% minimum for abbreviated text
        const MIN_WIDTH_FOR_INITIAL = 2; // 2% minimum for just first letter
        
        // Apply intelligent text filtering
        segmentsWithWidth.forEach((segment, index) => {
            const width = segment.widthPercent;
            const soilType = segment.soilType;
            
            if (width >= MIN_WIDTH_FOR_FULL_TEXT) {
                // Show full text for dominant segments
                segment.displayText = soilType;
            } else if (width >= MIN_WIDTH_FOR_ABBREVIATED) {
                // Show abbreviated text for medium segments
                segment.displayText = getAbbreviatedSoilType(soilType);
            } else if (width >= MIN_WIDTH_FOR_INITIAL) {
                // Show just first letter for small segments
                segment.displayText = soilType.charAt(0).toUpperCase();
            } else {
                // No text for very small segments
                segment.displayText = '';
            }
        });
        
        // Additional rule: Only show text for top 5 most dominant soil types
        // to prevent overcrowding even with large segments
        const topDominantTypes = sortedByDominance.slice(0, 5).map(s => s.soilType);
        
        segmentsWithWidth.forEach(segment => {
            if (!topDominantTypes.includes(segment.soilType)) {
                segment.displayText = ''; // Hide text for less dominant types
            }
        });
        
        // Final spacing check: ensure minimum 60px between text labels
        const textSegments = segmentsWithWidth.filter(s => s.displayText !== '');
        let cumulativeWidth = 0;
        let lastTextPosition = -60; // Start with offset to allow first text
        
        segmentsWithWidth.forEach(segment => {
            const segmentStartPosition = cumulativeWidth;
            const segmentWidth = segment.widthPercent;
            
            if (segment.displayText !== '') {
                // Check if there's enough space from the last text
                const pixelWidth = (segmentWidth / 100) * 800; // Assume ~800px banner width
                const distanceFromLastText = segmentStartPosition - lastTextPosition;
                
                if (distanceFromLastText < 6 && lastTextPosition !== -60) { // 6% minimum spacing
                    segment.displayText = ''; // Hide text if too close to previous
                } else {
                    lastTextPosition = segmentStartPosition + (segmentWidth / 2); // Mark center position
                }
            }
            
            cumulativeWidth += segmentWidth;
        });
        
        console.log('🎯 Intelligent text filtering applied:', 
            segmentsWithWidth.filter(s => s.displayText !== '').map(s => 
                `${s.soilType} (${s.widthPercent.toFixed(1)}%): "${s.displayText}"`
            )
        );
        
        return segmentsWithWidth;
    }
    
    function getAbbreviatedSoilType(soilType) {
        // Create intelligent abbreviations for common soil types
        const abbreviations = {
            'Clay': 'Clay',
            'Sand': 'Sand',
            'Silt': 'Silt',
            'Gravel': 'Grvl',
            'SandGravel': 'S&G',
            'ClayGravel': 'C&G',
            'SiltGravel': 'Si&G',
            'ClayStone': 'ClSt',
            'SandStone': 'SdSt',
            'Organic': 'Org',
            'Till': 'Till',
            'Bedrock': 'Rock'
        };
        
        // Try exact match first
        if (abbreviations[soilType]) {
            return abbreviations[soilType];
        }
        
        // Try partial matches
        for (const [full, abbrev] of Object.entries(abbreviations)) {
            if (soilType.includes(full)) {
                return abbrev;
            }
        }
        
        // Fallback: take first 4 characters
        return soilType.substring(0, 4);
    }
    
    function getSoilClass(soilType) {
        const soilTypeLower = soilType.toLowerCase();
        
        if (soilTypeLower.includes('clay')) return 'soil-clay';
        if (soilTypeLower.includes('sand')) return 'soil-sand';
        if (soilTypeLower.includes('silt')) return 'soil-silt';
        if (soilTypeLower.includes('gravel')) return 'soil-gravel';
        if (soilTypeLower.includes('rock')) return 'soil-rock';
        if (soilTypeLower.includes('organic')) return 'soil-organic';
        if (soilTypeLower.includes('till')) return 'soil-till';
        if (soilTypeLower.includes('bedrock')) return 'soil-bedrock';
        
        return 'soil-unknown';
    }
    
    function updateForestryTypeBanner(filteredData) {
        console.log('🌲 Updating forestry type banner with', filteredData.length, 'data points');
        
        const forestryBannerContainer = document.getElementById('forestry-banner-container');
        if (!forestryBannerContainer) {
            console.error('❌ Forestry banner container not found');
            return;
        }
        
        if (!filteredData || filteredData.length === 0) {
            forestryBannerContainer.innerHTML = '<div class="forestry-banner-no-data">No forestry data available</div>';
            return;
        }
        
        // Sort data by KP to show forestry types in sequence
        const sortedData = filteredData
            .map(row => ({
                kp: parseFloat(row.KP),
                treeType: row['Primary_Tree_Type'] || 'Unknown',
                canopyHeight: parseFloat(row['Canopy_Height']) || 0
            }))
            .filter(item => !isNaN(item.kp))
            .sort((a, b) => a.kp - b.kp);
        
        if (sortedData.length === 0) {
            forestryBannerContainer.innerHTML = '<div class="forestry-banner-no-data">No valid forestry data</div>';
            return;
        }
        
        console.log('🌲 Forestry data by KP:', sortedData.slice(0, 10)); // Show first 10 for debugging
        
        // Group consecutive segments of the same tree type
        const forestrySegments = [];
        let currentSegment = null;
        
        sortedData.forEach((item, index) => {
            if (!currentSegment || currentSegment.treeType !== item.treeType) {
                // Start new segment
                if (currentSegment) {
                    // Set end KP and canopy height for previous segment
                    currentSegment.endKP = sortedData[index - 1].kp;
                    currentSegment.endCanopyHeight = sortedData[index - 1].canopyHeight;
                    forestrySegments.push(currentSegment);
                }
                currentSegment = {
                    treeType: item.treeType,
                    startIndex: index,
                    startKP: item.kp,
                    startCanopyHeight: item.canopyHeight,
                    count: 1
                };
            } else {
                // Continue current segment
                currentSegment.count++;
            }
        });
        
        // Add the last segment
        if (currentSegment) {
            // Set end KP and canopy height for last segment
            currentSegment.endKP = sortedData[sortedData.length - 1].kp;
            currentSegment.endCanopyHeight = sortedData[sortedData.length - 1].canopyHeight;
            forestrySegments.push(currentSegment);
        }
        
        // Apply intelligent text filtering for KP-based segments
        const segmentsWithSmartText = applyIntelligentForestryFiltering(forestrySegments, sortedData.length);
        
        // Generate banner HTML in KP order
        let bannerHTML = '';
        segmentsWithSmartText.forEach(segment => {
            const widthPercent = (segment.count / sortedData.length) * 100;
            const forestClass = getForestClass(segment.treeType);
            
            // Format KP values
            const formatKP = (kp) => {
                const kpMajor = Math.floor(kp / 1000);
                const kpMinor = Math.round(kp % 1000);
                return `${kpMajor}+${kpMinor.toString().padStart(3, '0')}`;
            };
            
            // Create compact tooltip format for forestry type with canopy height
            const tooltip = `${segment.treeType} | ${formatKP(segment.startKP)} to ${formatKP(segment.endKP)} | Canopy Height: ${segment.startCanopyHeight.toFixed(1)}m`;
            
            bannerHTML += `
                <div class="forestry-segment ${forestClass}" 
                     style="width: ${widthPercent}%"
                     title="${tooltip}">
                    ${segment.displayText}
                </div>
            `;
        });
        
        forestryBannerContainer.innerHTML = bannerHTML;
        console.log('✅ Forestry type banner updated successfully');
    }
    
    function applyIntelligentForestryFiltering(forestrySegments, totalCount) {
        console.log('🧠 Applying intelligent forestry text filtering...');
        
        // Calculate width percentages and apply display rules
        const segmentsWithWidth = forestrySegments.map(segment => {
            const widthPercent = (segment.count / totalCount) * 100;
            
            // Define minimum width thresholds
            const MIN_WIDTH_FOR_FULL_TEXT = 8;
            const MIN_WIDTH_FOR_ABBREVIATED = 4;
            const MIN_WIDTH_FOR_INITIAL = 2;
            
            let displayText = '';
            
            if (widthPercent >= MIN_WIDTH_FOR_FULL_TEXT) {
                displayText = segment.treeType;
            } else if (widthPercent >= MIN_WIDTH_FOR_ABBREVIATED) {
                displayText = getAbbreviatedForestType(segment.treeType);
            } else if (widthPercent >= MIN_WIDTH_FOR_INITIAL) {
                displayText = segment.treeType.charAt(0);
            }
            
            return {
                ...segment,
                widthPercent,
                displayText
            };
        });
        
        // Show text only for top 5 most dominant types
        const topSegments = segmentsWithWidth.slice(0, 5);
        const otherSegments = segmentsWithWidth.slice(5).map(s => ({ ...s, displayText: '' }));
        
        const allSegments = [...topSegments, ...otherSegments];
        
        // Apply spacing check to prevent overlaps
        let lastTextPosition = -60; // Start position
        allSegments.forEach((segment, index) => {
            const segmentStartPosition = allSegments.slice(0, index).reduce((sum, s) => sum + s.widthPercent, 0);
            const segmentWidth = segment.widthPercent;
            
            if (segment.displayText !== '') {
                const distanceFromLastText = segmentStartPosition - lastTextPosition;
                
                if (distanceFromLastText < 6 && lastTextPosition !== -60) { // 6% minimum spacing
                    segment.displayText = ''; // Hide text if too close to previous
                } else {
                    lastTextPosition = segmentStartPosition + (segmentWidth / 2); // Mark center position
                }
            }
        });
        
        console.log('🌲 Intelligent forestry text filtering applied:', 
            allSegments.filter(s => s.displayText !== '').map(s => 
                `${s.treeType} (${s.widthPercent.toFixed(1)}%): "${s.displayText}"`
            )
        );
        
        return allSegments;
    }
    
    function getAbbreviatedForestType(treeType) {
        // Create intelligent abbreviations for common tree types
        const abbreviations = {
            'Coniferous': 'Conif',
            'Deciduous': 'Decid',
            'Mixed': 'Mixed',
            'Pine': 'Pine',
            'Spruce': 'Spruce',
            'Fir': 'Fir',
            'Cedar': 'Cedar',
            'Birch': 'Birch',
            'Aspen': 'Aspen',
            'Maple': 'Maple',
            'Oak': 'Oak',
            'Poplar': 'Poplar'
        };
        
        // Try exact match first
        if (abbreviations[treeType]) {
            return abbreviations[treeType];
        }
        
        // Try partial matches
        for (const [full, abbrev] of Object.entries(abbreviations)) {
            if (treeType.includes(full)) {
                return abbrev;
            }
        }
        
        // Fallback: take first 4 characters
        return treeType.substring(0, 4);
    }
    
    function getForestClass(treeType) {
        const treeTypeLower = treeType.toLowerCase();
        
        if (treeTypeLower.includes('coniferous') || treeTypeLower.includes('conifer')) return 'forest-coniferous';
        if (treeTypeLower.includes('deciduous')) return 'forest-deciduous';
        if (treeTypeLower.includes('mixed')) return 'forest-mixed';
        if (treeTypeLower.includes('pine')) return 'forest-pine';
        if (treeTypeLower.includes('spruce')) return 'forest-spruce';
        if (treeTypeLower.includes('fir')) return 'forest-fir';
        if (treeTypeLower.includes('cedar')) return 'forest-cedar';
        if (treeTypeLower.includes('birch')) return 'forest-birch';
        if (treeTypeLower.includes('aspen')) return 'forest-aspen';
        if (treeTypeLower.includes('maple')) return 'forest-maple';
        if (treeTypeLower.includes('oak')) return 'forest-oak';
        if (treeTypeLower.includes('poplar')) return 'forest-poplar';
        
        return 'forest-unknown';
    }
    
    function updateConstructionTypeBanner(filteredData) {
        console.log('🏗️ Updating construction type banner with', filteredData.length, 'data points');
        
        const constructionBannerContainer = document.getElementById('construction-banner-container');
        if (!constructionBannerContainer) {
            console.error('❌ Construction banner container not found');
            return;
        }
        
        if (!filteredData || filteredData.length === 0) {
            constructionBannerContainer.innerHTML = '<div class="construction-banner-no-data">No construction data available</div>';
            return;
        }
        
        // Sort data by KP to show construction types in sequence
        const sortedData = filteredData
            .map(row => ({
                kp: parseFloat(row.KP),
                constructionType: row['Construction_Type'] || 
                                row['Construction Type'] || 
                                row['ConstructionType'] || 
                                row['construction_type'] || 
                                row['Type'] ||
                                'Unknown'
            }))
            .filter(item => !isNaN(item.kp))
            .sort((a, b) => a.kp - b.kp);
        
        if (sortedData.length === 0) {
            constructionBannerContainer.innerHTML = '<div class="construction-banner-no-data">No valid construction data</div>';
            return;
        }
        
        console.log('🏗️ Construction data by KP:', sortedData.slice(0, 10)); // Show first 10 for debugging
        
        // Group consecutive segments of the same construction type
        const constructionSegments = [];
        let currentSegment = null;
        
        sortedData.forEach((item, index) => {
            if (!currentSegment || currentSegment.constructionType !== item.constructionType) {
                // Start new segment
                if (currentSegment) {
                    // Set end KP for previous segment
                    currentSegment.endKP = sortedData[index - 1].kp;
                    currentSegment.endSlope = sortedData[index - 1].slope || 0;
                    constructionSegments.push(currentSegment);
                }
                currentSegment = {
                    constructionType: item.constructionType,
                    startIndex: index,
                    startKP: item.kp,
                    startSlope: item.slope || 0,
                    count: 1
                };
            } else {
                // Continue current segment
                currentSegment.count++;
            }
        });
        
        // Add the last segment
        if (currentSegment) {
            // Set end KP for last segment
            currentSegment.endKP = sortedData[sortedData.length - 1].kp;
            currentSegment.endSlope = sortedData[sortedData.length - 1].slope || 0;
            constructionSegments.push(currentSegment);
        }
        
        // Apply intelligent text filtering for KP-based segments
        const segmentsWithSmartText = applyIntelligentConstructionFiltering(constructionSegments, sortedData.length);
        
        // Generate banner HTML in KP order
        let bannerHTML = '';
        segmentsWithSmartText.forEach(segment => {
            const widthPercent = (segment.count / sortedData.length) * 100;
            const constructionClass = getConstructionClass(segment.constructionType);
            
            // Format KP values
            const formatKP = (kp) => {
                const kpMajor = Math.floor(kp / 1000);
                const kpMinor = Math.round(kp % 1000);
                return `${kpMajor}+${kpMinor.toString().padStart(3, '0')}`;
            };
            
            // Create compact tooltip format that works better with browser tooltips
            const tooltip = `${segment.constructionType} | ${formatKP(segment.startKP)} to ${formatKP(segment.endKP)} | Slope: ${segment.startSlope.toFixed(1)}°`;
            
            bannerHTML += `
                <div class="construction-segment ${constructionClass}" 
                     style="width: ${widthPercent}%"
                     title="${tooltip}">
                    ${segment.displayText}
                </div>
            `;
        });
        
        constructionBannerContainer.innerHTML = bannerHTML;
        console.log('✅ Construction type banner updated successfully');
    }
    
    function applyIntelligentConstructionFiltering(constructionSegments, totalCount) {
        console.log('🧠 Applying intelligent construction text filtering...');
        
        // Calculate width percentages and apply display rules
        const segmentsWithWidth = constructionSegments.map(segment => {
            const widthPercent = (segment.count / totalCount) * 100;
            
            // Define minimum width thresholds (more lenient for construction types)
            const MIN_WIDTH_FOR_FULL_TEXT = 5; // Reduced from 8 to show more labels
            const MIN_WIDTH_FOR_ABBREVIATED = 2.5; // Reduced from 4
            const MIN_WIDTH_FOR_INITIAL = 1; // Reduced from 2
            
            let displayText = '';
            
            if (widthPercent >= MIN_WIDTH_FOR_FULL_TEXT) {
                displayText = segment.constructionType;
            } else if (widthPercent >= MIN_WIDTH_FOR_ABBREVIATED) {
                displayText = getAbbreviatedConstructionType(segment.constructionType);
            } else if (widthPercent >= MIN_WIDTH_FOR_INITIAL) {
                displayText = segment.constructionType.charAt(0);
            }
            
            return {
                ...segment,
                widthPercent,
                displayText
            };
        });
        
        // Show text only for top 5 most dominant types
        const topSegments = segmentsWithWidth.slice(0, 5);
        const otherSegments = segmentsWithWidth.slice(5).map(s => ({ ...s, displayText: '' }));
        
        const allSegments = [...topSegments, ...otherSegments];
        
        // Apply spacing check to prevent overlaps
        let lastTextPosition = -60; // Start position
        allSegments.forEach((segment, index) => {
            const segmentStartPosition = allSegments.slice(0, index).reduce((sum, s) => sum + s.widthPercent, 0);
            const segmentWidth = segment.widthPercent;
            
            if (segment.displayText !== '') {
                const distanceFromLastText = segmentStartPosition - lastTextPosition;
                
                if (distanceFromLastText < 3 && lastTextPosition !== -60) { // 3% minimum spacing (reduced for more labels)
                    segment.displayText = ''; // Hide text if too close to previous
                } else {
                    lastTextPosition = segmentStartPosition + (segmentWidth / 2); // Mark center position
                }
            }
        });
        
        console.log('🏗️ Intelligent construction text filtering applied:', 
            allSegments.filter(s => s.displayText !== '').map(s => 
                `${s.constructionType} (${s.widthPercent.toFixed(1)}%): "${s.displayText}"`
            )
        );
        
        return allSegments;
    }
    
    function getAbbreviatedConstructionType(constructionType) {
        // Create intelligent abbreviations for construction types
        const abbreviations = {
            'Dry Land': 'Dry',
            'Low Lying': 'Low',
            'HDB': 'HDB',
            'HDD': 'HDD',
            'Horizontal Directional Drilling': 'HDD',
            'Horizontal Boring': 'HDB',
            'Open Cut': 'Open',
            'Trenching': 'Trench'
        };
        
        // Try exact match first
        if (abbreviations[constructionType]) {
            return abbreviations[constructionType];
        }
        
        // Try partial matches
        for (const [full, abbrev] of Object.entries(abbreviations)) {
            if (constructionType.includes(full)) {
                return abbrev;
            }
        }
        
        // Fallback: take first 4 characters
        return constructionType.substring(0, 4);
    }
    
    function getConstructionClass(constructionType) {
        const constructionTypeLower = constructionType.toLowerCase();
        
        console.log('🎨 Mapping construction type:', constructionType, '→', constructionTypeLower);
        
        // More flexible matching for construction types
        if (constructionTypeLower.includes('dry') || 
            constructionTypeLower.includes('land') ||
            constructionTypeLower.includes('open') ||
            constructionTypeLower.includes('trench')) {
            return 'construction-dry-land';
        }
        
        if (constructionTypeLower.includes('low') || 
            constructionTypeLower.includes('lying') ||
            constructionTypeLower.includes('wet')) {
            return 'construction-low-lying';
        }
        
        if (constructionTypeLower.includes('hdb') || 
            constructionTypeLower.includes('horizontal boring') ||
            constructionTypeLower.includes('bore')) {
            return 'construction-hdb';
        }
        
        if (constructionTypeLower.includes('hdd') || 
            constructionTypeLower.includes('horizontal directional') ||
            constructionTypeLower.includes('directional')) {
            return 'construction-hdd';
        }
        
        console.log('⚠️ Unknown construction type, using default:', constructionType);
        return 'construction-unknown';
    }
    
    function updateTerrainCompass(filteredData) {
        console.log('🧭 Updating terrain compass with', filteredData.length, 'data points');
        
        const additionalCharts = document.getElementById('additional-charts');
        if (!additionalCharts) {
            console.error('❌ Additional charts element not found');
            return;
        }
        
        if (!filteredData || filteredData.length === 0) {
            additionalCharts.innerHTML = '<div class="terrain-compass-no-data">No terrain data available</div>';
            return;
        }
        
        // Extract terrain data from PostgreSQL database fields
        // Pipeline direction (black line) - from pipeline_vector_analysis.azimuth_degrees
        const azimuthData = filteredData.map(row => parseFloat(row.azimuth_degrees)).filter(val => !isNaN(val));
        
        // Deflection angle - from pipeline_vector_analysis.deflection_angle
        const deflectionData = filteredData.map(row => parseFloat(row.deflection_angle)).filter(val => !isNaN(val));
        
        // Slope aspect (red line) - from pipeline_terrain_analysis.slope_aspect_degrees
        const aspectData = filteredData.map(row => parseFloat(row.slope_aspect_degrees)).filter(val => !isNaN(val));
        
        // Slope numeric values - from pipeline_terrain_analysis.slope_degrees
        const slopeData = filteredData.map(row => parseFloat(row.slope_degrees)).filter(val => !isNaN(val));
        
        // Elevation numeric values - from pipeline_terrain_analysis.elevation_m
        const elevationData = filteredData.map(row => parseFloat(row.elevation_m)).filter(val => !isNaN(val));
        
        console.log('📊 Terrain data extracted:', {
            elevation: elevationData.length,
            slope: slopeData.length,
            deflection: deflectionData.length,
            azimuth: azimuthData.length,
            aspect: aspectData.length
        });
        
        // Debug: Check if terrain data is missing
        const totalPoints = filteredData.length;
        const missingTerrain = filteredData.filter(row => 
            row.elevation_m === null || row.elevation_m === undefined ||
            row.slope_degrees === null || row.slope_degrees === undefined ||
            row.slope_aspect_degrees === null || row.slope_aspect_degrees === undefined
        ).length;
        
        console.log('🔍 Terrain data availability:', {
            totalPoints: totalPoints,
            missingTerrainData: missingTerrain,
            terrainDataCoverage: `${((totalPoints - missingTerrain) / totalPoints * 100).toFixed(1)}%`
        });
        
        // Debug: Show sample of actual data
        console.log('🔍 Sample terrain data:', filteredData.slice(0, 3).map(row => ({
            KP: row.KP,
            elevation_m: row.elevation_m,
            slope_degrees: row.slope_degrees,
            slope_aspect_degrees: row.slope_aspect_degrees,
            azimuth_degrees: row.azimuth_degrees,
            deflection_angle: row.deflection_angle
        })));
        
        // Calculate statistics
        const elevationStats = calculateStats(elevationData);
        const slopeStats = calculateStats(slopeData);
        const deflectionStats = calculateStats(deflectionData);
        
        // Calculate average directions
        const avgAzimuth = azimuthData.length > 0 ? azimuthData.reduce((a, b) => a + b, 0) / azimuthData.length : 0;
        const avgAspect = aspectData.length > 0 ? aspectData.reduce((a, b) => a + b, 0) / aspectData.length : 0;
        
        console.log('🧭 Direction calculations:', { avgAzimuth, avgAspect });
        
        // Create the restructured terrain compass HTML
        additionalCharts.innerHTML = `
            <!-- Sub-headers positioned right under main Terrain header -->
            <div style="display: flex; margin: -10px 0 10px 0; padding: 0 15px;">
                <div style="font-size: 12px; font-weight: bold; color: #003366; flex: 1;">Terrain Conditions</div>
                <div style="font-size: 12px; font-weight: bold; color: #003366; flex: 1; padding-left: 10px;">Soil Classification</div>
            </div>
            <div class="terrain-compass-container">
                <div class="terrain-widget-left">
                    
                    <!-- Legend moved to top, side by side -->
                    <div class="compass-legend-top">
                        <div class="legend-item">
                            <div class="legend-line pipeline-legend"></div>
                            <span>Pipeline Direction</span>
                        </div>
                        <div class="legend-item">
                            <div class="legend-line slope-legend"></div>
                            <span>Slope Aspect</span>
                        </div>
                    </div>
                    
                    <!-- Compass in middle -->
                    <div class="compass-section">
                        <div class="compass-circle">
                            <div class="compass-labels" id="compass-labels">
                                <div class="compass-n">N</div>
                                <div class="compass-e">E</div>
                                <div class="compass-s">S</div>
                                <div class="compass-w">W</div>
                            </div>
                            <div class="compass-direction">
                                <div class="pipeline-direction" id="pipeline-direction"></div>
                            </div>
                            <div class="compass-direction">
                                <div class="slope-aspect" id="slope-aspect"></div>
                            </div>
                        </div>
                    </div>
                    
                    <!-- Stats moved to bottom -->
                    <div class="terrain-stats">
                        <div class="terrain-stat-header">
                            <span>Min</span>
                            <span>Ave</span>
                            <span>Max</span>
                        </div>
                        <div class="terrain-stat-row">
                            <div class="terrain-stat-label">Elevation</div>
                            <div class="terrain-stat-values">
                                <div class="terrain-stat-value">${elevationStats.min.toFixed(0)}m</div>
                                <div class="terrain-stat-value">${elevationStats.avg.toFixed(0)}m</div>
                                <div class="terrain-stat-value">${elevationStats.max.toFixed(0)}m</div>
                            </div>
                        </div>
                        <div class="terrain-stat-row">
                            <div class="terrain-stat-label">Slope</div>
                            <div class="terrain-stat-values">
                                <div class="terrain-stat-value">${slopeStats.min.toFixed(1)}°</div>
                                <div class="terrain-stat-value">${slopeStats.avg.toFixed(1)}°</div>
                                <div class="terrain-stat-value">${slopeStats.max.toFixed(1)}°</div>
                            </div>
                        </div>
                        <div class="terrain-stat-row">
                            <div class="terrain-stat-label">Deflection Angle</div>
                            <div class="terrain-stat-values">
                                <div class="terrain-stat-value">${deflectionStats.min.toFixed(1)}°</div>
                                <div class="terrain-stat-value">${deflectionStats.avg.toFixed(1)}°</div>
                                <div class="terrain-stat-value">${deflectionStats.max.toFixed(1)}°</div>
                            </div>
                        </div>
                    </div>
                </div>
                
                <!-- Grey breaker line (half width) -->
                <div class="terrain-divider"></div>
                
                <!-- Soil Classification Pie Chart -->
                <div class="terrain-widget-right">
                    
                    <!-- Pie chart at same level as compass -->
                    <div class="pie-chart-section">
                        <div class="pie-chart-circle">
                            <div class="pie-chart-content" id="soil-pie-chart">
                                <!-- Pie chart will be generated here -->
                            </div>
                        </div>
                    </div>
                    
                    <!-- Legend aligned with stats -->
                    <div class="pie-chart-stats">
                        <div class="pie-chart-legend" id="pie-chart-legend">
                            <!-- Legend will be generated here -->
                        </div>
                    </div>
                </div>
            </div>
        `;
        
        // Update compass directions
        updateCompassDirections(avgAzimuth, avgAspect);
        
        // Generate soil classification pie chart
        generateSoilPieChart(filteredData);
        
        console.log('✅ Terrain compass updated successfully');
    }
    
    function calculateStats(data) {
        if (data.length === 0) return { min: 0, avg: 0, max: 0 };
        
        const min = Math.min(...data);
        const max = Math.max(...data);
        const avg = data.reduce((a, b) => a + b, 0) / data.length;
        
        return { min, avg, max };
    }
    
    function updateCompassDirections(azimuth, aspect) {
        const compassLabels = document.getElementById('compass-labels');
        const slopeAspect = document.getElementById('slope-aspect');
        
        if (compassLabels) {
            // Rotate compass labels so pipeline (horizontal line) shows correct direction
            // Negative rotation because we want the compass to rotate opposite to show correct orientation
            compassLabels.style.transform = `rotate(${-azimuth}deg)`;
            console.log(`🧭 Compass rotated to show pipeline direction: ${azimuth.toFixed(1)}°`);
        }
        
        if (slopeAspect) {
            // Convert aspect to rotation relative to pipeline direction
            const relativeAspect = aspect - azimuth;
            slopeAspect.style.transform = `rotate(${relativeAspect}deg)`;
            console.log(`🔴 Slope aspect set to ${aspect.toFixed(1)}° (relative: ${relativeAspect.toFixed(1)}°)`);
        }
    }
    
    function updateGridLines() {
        const gridContainer = document.getElementById('grid-lines-container');
        const markersContainer = document.getElementById('kp-markers');
        
        if (!gridContainer || !markersContainer) return;
        
        // Clear existing grid lines and markers
        gridContainer.innerHTML = '';
        markersContainer.innerHTML = '';
        
        const startKp = parseFloat(kpStartSlider.value);
        const endKp = parseFloat(kpEndSlider.value);
        const range = endKp - startKp;
        
        if (range <= 0) return;
        
        // Get container width to calculate optimal spacing
        const containerWidth = gridContainer.offsetWidth || 800; // fallback width
        const minMarkerSpacing = 80; // Minimum pixels between markers for readability
        const maxMarkers = Math.floor(containerWidth / minMarkerSpacing);
        
        // Calculate appropriate intervals based on range and available space
        let gridInterval, markerInterval;
        
        if (range <= 50) {
            gridInterval = 10;
            markerInterval = 10;
        } else if (range <= 200) {
            gridInterval = 10;
            markerInterval = 50;
        } else if (range <= 500) {
            gridInterval = 50;
            markerInterval = 100;
        } else if (range <= 1000) {
            gridInterval = 50;
            markerInterval = 200;
        } else if (range <= 5000) {
            gridInterval = 100;
            markerInterval = 500;
        } else if (range <= 10000) {
            gridInterval = 200;
            markerInterval = 1000;
        } else {
            gridInterval = 500;
            markerInterval = 2000;
        }
        
        // Adjust marker interval if we still have too many markers
        const estimatedMarkers = Math.floor(range / markerInterval);
        if (estimatedMarkers > maxMarkers) {
            markerInterval = Math.ceil(range / maxMarkers / 100) * 100; // Round to nearest 100
        }
        
        // Create grid lines (more frequent, subtle)
        const firstGridKp = Math.ceil(startKp / gridInterval) * gridInterval;
        for (let kp = firstGridKp; kp <= endKp; kp += gridInterval) {
            const percent = ((kp - startKp) / range) * 100;
            
            const gridLine = document.createElement('div');
            gridLine.className = 'grid-line';
            if (kp % (gridInterval * 5) === 0) {
                gridLine.className += ' major';
            }
            gridLine.style.left = `${percent}%`;
            gridContainer.appendChild(gridLine);
        }
        
        // Create markers (less frequent, readable)
        const firstMarkerKp = Math.ceil(startKp / markerInterval) * markerInterval;
        const markers = [];
        
        // Collect all marker KP values first
        for (let kp = firstMarkerKp; kp <= endKp; kp += markerInterval) {
            markers.push(kp);
        }
        
        // Create marker elements
        markers.forEach((kp, index) => {
            // Calculate percentage within the content area (accounting for padding)
            const percent = ((kp - startKp) / range) * 100;
            
            const marker = document.createElement('div');
            marker.className = 'kp-marker';
            if (kp % (markerInterval * 2) === 0) {
                marker.className += ' major';
            }
            
            // Add special classes for edge markers
            if (index === 0) {
                marker.className += ' first-marker';
            }
            if (index === markers.length - 1) {
                marker.className += ' last-marker';
            }
            
            // Position marker within the padded container
            marker.style.left = `${percent}%`;
            marker.textContent = formatKP(kp);
            markersContainer.appendChild(marker);
        });
    }
    
    function generateSoilPieChart(filteredData) {
        console.log('🥧 Generating soil classification pie chart...');
        
        const pieChartContainer = document.getElementById('soil-pie-chart');
        const pieChartLegend = document.getElementById('pie-chart-legend');
        
        if (!pieChartContainer || !pieChartLegend) {
            console.error('❌ Pie chart containers not found');
            return;
        }
        
        if (!filteredData || filteredData.length === 0) {
            pieChartContainer.innerHTML = '<div class="pie-chart-no-data">No soil data available</div>';
            pieChartLegend.innerHTML = '';
            return;
        }
        
        // Extract and aggregate soil data by area
        const soilAreaData = {};
        let totalArea = 0;
        
        filteredData.forEach(row => {
            const soilType = row['Soil Classification'] || 'Unknown';
            const area = parseFloat(row['Area_Ha']) || 0;
            
            if (area > 0) {
                if (!soilAreaData[soilType]) {
                    soilAreaData[soilType] = 0;
                }
                soilAreaData[soilType] += area;
                totalArea += area;
            }
        });
        
        if (totalArea === 0) {
            pieChartContainer.innerHTML = '<div class="pie-chart-no-data">No valid area data</div>';
            pieChartLegend.innerHTML = '';
            return;
        }
        
        // Convert to array and sort by area (largest first)
        const soilSegments = Object.entries(soilAreaData)
            .map(([soilType, area]) => ({
                soilType,
                area,
                percentage: (area / totalArea) * 100
            }))
            .sort((a, b) => b.area - a.area);
        
        console.log(`📊 Soil pie chart data:`, soilSegments.map(s => 
            `${s.soilType}: ${s.area.toFixed(1)} Ha (${s.percentage.toFixed(1)}%)`
        ));
        
        // Generate SVG pie chart (same size as compass)
        const svgSize = 150;
        const radius = 75; // Maximum radius to fill circle completely to edge
        const centerX = svgSize / 2;
        const centerY = svgSize / 2;
        
        let currentAngle = 0;
        let pathElements = '';
        let legendHTML = '';
        
        soilSegments.forEach((segment, index) => {
            const angle = (segment.percentage / 100) * 2 * Math.PI;
            const endAngle = currentAngle + angle;
            
            // Calculate path coordinates
            const x1 = centerX + radius * Math.cos(currentAngle);
            const y1 = centerY + radius * Math.sin(currentAngle);
            const x2 = centerX + radius * Math.cos(endAngle);
            const y2 = centerY + radius * Math.sin(endAngle);
            
            const largeArcFlag = angle > Math.PI ? 1 : 0;
            
            // Create SVG path
            const pathData = [
                `M ${centerX} ${centerY}`,
                `L ${x1} ${y1}`,
                `A ${radius} ${radius} 0 ${largeArcFlag} 1 ${x2} ${y2}`,
                'Z'
            ].join(' ');
            
            // Get soil color
            const soilClass = getSoilClass(segment.soilType);
            const color = getSoilColor(soilClass);
            
            pathElements += `
                <path d="${pathData}" 
                      fill="${color}" 
                      stroke="white" 
                      stroke-width="1"
                      class="pie-slice"
                      data-soil="${segment.soilType}"
                      data-area="${segment.area.toFixed(1)}"
                      data-percentage="${segment.percentage.toFixed(1)}">
                    <title>${segment.soilType}: ${segment.area.toFixed(1)} Ha (${segment.percentage.toFixed(1)}%)</title>
                </path>
            `;
            
            // Create legend entry (only for segments > 3%)
            if (segment.percentage > 3) {
                legendHTML += `
                    <div class="pie-legend-item">
                        <div class="pie-legend-label">
                            <div class="pie-legend-color" style="background-color: ${color}"></div>
                            ${segment.soilType}
                        </div>
                        <div class="pie-legend-values">
                            <div class="pie-legend-value">${segment.percentage.toFixed(1)}%</div>
                        </div>
                    </div>
                `;
            }
            
            currentAngle = endAngle;
        });
        
        // Create SVG
        pieChartContainer.innerHTML = `
            <svg width="${svgSize}" height="${svgSize}" viewBox="0 0 ${svgSize} ${svgSize}">
                ${pathElements}
            </svg>
        `;
        
        // Create legend
        pieChartLegend.innerHTML = legendHTML;
        
        console.log('✅ Soil pie chart generated successfully');
    }
    
    function getSoilColor(soilClass) {
        // Return colors that match the soil classification banner
        const colorMap = {
            'soil-clay': '#8B4513',
            'soil-sand': '#F4A460',
            'soil-silt': '#D2B48C',
            'soil-gravel': '#696969',
            'soil-rock': '#2F4F4F',
            'soil-organic': '#654321',
            'soil-till': '#A0522D',
            'soil-bedrock': '#1C1C1C',
            'soil-unknown': '#808080'
        };
        
        return colorMap[soilClass] || '#808080';
    }
    
    function initializeMap() {
        console.log('🗺️ Initializing OpenLayers map...');
        
        try {
            // Define base layers
            satelliteLayer = new ol.layer.Tile({
                source: new ol.source.XYZ({
                    url: 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
                    attributions: '© Esri — Source: Esri, i-cubed, USDA, USGS, AEX, GeoEye, Getmapping, Aerogrid, IGN, IGP, UPR-EGP, and the GIS User Community'
                })
            });
            
            terrainLayer = new ol.layer.Tile({
                source: new ol.source.XYZ({
                    url: 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}',
                    attributions: '© Esri — Esri, DeLorme, NAVTEQ, TomTom, Intermap, iPC, USGS, FAO, NPS, NRCAN, GeoBase, Kadaster NL, Ordnance Survey, Esri Japan, METI, Esri China (Hong Kong), and the GIS User Community'
                })
            });
            
            // Create vector sources for different data types
            vectorSource = new ol.source.Vector();
            const kpMarkersSource = new ol.source.Vector();
            const shapefileSource = new ol.source.Vector();
            
            // Create vector layers
            vectorLayer = new ol.layer.Vector({
                source: vectorSource,
                style: new ol.style.Style({
                    stroke: new ol.style.Stroke({
                        color: '#003366',
                        width: 3
                    }),
                    fill: new ol.style.Fill({
                        color: 'rgba(0, 51, 102, 0.1)'
                    })
                })
            });
            
            kpMarkersLayer = new ol.layer.Vector({
                source: kpMarkersSource,
                style: new ol.style.Style({
                    image: new ol.style.Circle({
                        radius: 6,
                        fill: new ol.style.Fill({
                            color: '#FF6B35'
                        }),
                        stroke: new ol.style.Stroke({
                            color: '#000',
                            width: 2
                        })
                    })
                })
            });
            
            shapefileLayer = new ol.layer.Vector({
                source: shapefileSource,
                style: new ol.style.Style({
                    stroke: new ol.style.Stroke({
                        color: '#4CAF50',
                        width: 4
                    })
                })
            });
            
            // Initialize OpenLayers map
            pipelineMap = new ol.Map({
                target: 'pipeline-map',
                layers: [
                    satelliteLayer, // Default base layer
                    vectorLayer,
                    kpMarkersLayer,
                    shapefileLayer
                ],
                view: new ol.View({
                    center: ol.proj.fromLonLat([-122.0, 54.2]), // Pipeline area center
                    zoom: 8
                })
            });
            
            // Store layer references for compatibility
            pipelineLayer = vectorLayer;
            window.kpMarkersLayer = kpMarkersLayer;
            window.shapefileLayer = shapefileLayer;
            
            // Also store sources for easy access
            window.kpMarkersSource = kpMarkersSource;
            window.shapefileSource = shapefileSource;
            
            console.log('✅ OpenLayers map initialized successfully');
            console.log('✅ Layer groups initialized:', {
                pipelineLayer: !!pipelineLayer,
                kpMarkersLayer: !!kpMarkersLayer,
                shapefileLayer: !!shapefileLayer
            });
            
            // Add zoom change listener for dynamic KP marker display
            let currentZoom = pipelineMap.getView().getZoom();
            pipelineMap.getView().on('change:resolution', () => {
                const newZoom = pipelineMap.getView().getZoom();
                if (Math.abs(newZoom - currentZoom) > 0.5) { // Only update if significant zoom change
                    currentZoom = newZoom;
                    console.log(`🔍 Zoom changed to ${newZoom.toFixed(1)}, updating KP markers...`);
                    updateKPMarkersForZoom();
                }
            });
            
            // Add map type selector event listener
            const mapTypeSelector = document.getElementById('map-type-selector');
            if (mapTypeSelector) {
                mapTypeSelector.addEventListener('change', (e) => {
                    const layers = pipelineMap.getLayers();
                    
                    if (e.target.value === 'satellite') {
                        // Remove terrain, add satellite
                        layers.removeAt(0); // Remove first layer (base layer)
                        layers.insertAt(0, satelliteLayer);
                    } else {
                        // Remove satellite, add terrain
                        layers.removeAt(0); // Remove first layer (base layer)
                        layers.insertAt(0, terrainLayer);
                    }
                    
                    console.log(`🗺️ Switched to ${e.target.value} view`);
                });
            }
            
            // Apply dynamic rotation based on pipeline flow direction
            setTimeout(() => {
                applyMapOrientationBasedOnFlow();
            }, 1000);
            
        } catch (error) {
            console.error('❌ Error initializing OpenLayers map:', error);
        }
    }
    
    function applyMapOrientationBasedOnFlow() {
        console.log('🧭 Calculating map orientation based on pipeline flow direction...');
        
        try {
            // Get flow direction from project data or calculate from route geometry
            let flowDirection = getFlowDirectionFromProject();
            
            if (flowDirection === null) {
                // Calculate flow direction from route geometry if not specified
                flowDirection = calculateFlowDirectionFromRoute();
            }
            
            if (flowDirection !== null) {
                applyMapRotation(flowDirection);
            } else {
                console.warn('⚠️ Could not determine flow direction, using default orientation');
                // Apply default left-to-right orientation (180° rotation)
                applyMapRotation(180);
            }
            
        } catch (error) {
            console.error('❌ Error applying map orientation:', error);
            // Fallback to default orientation
            applyMapRotation(180);
        }
    }
    
    function getFlowDirectionFromProject() {
        // Check if project has flow direction metadata
        if (currentProjects && currentProjects.length > 0) {
            const project = currentProjects[0];
            
            // Check various possible field names for flow direction
            const flowDirection = project.flow_direction || 
                                project.kp_direction || 
                                project.pipeline_direction ||
                                (project.metadata && project.metadata.flow_direction) ||
                                (project.metadata && project.metadata.kp_direction);
            
            if (flowDirection) {
                console.log(`📊 Found flow direction in project data: ${flowDirection}`);
                
                // Convert text directions to degrees
                if (typeof flowDirection === 'string') {
                    const direction = flowDirection.toLowerCase();
                    if (direction.includes('east') || direction.includes('right')) return 90;
                    if (direction.includes('west') || direction.includes('left')) return 270;
                    if (direction.includes('north') || direction.includes('up')) return 0;
                    if (direction.includes('south') || direction.includes('down')) return 180;
                    
                    // Try to parse as number
                    const degrees = parseFloat(flowDirection);
                    if (!isNaN(degrees)) return degrees;
                }
                
                // If it's already a number
                if (typeof flowDirection === 'number') {
                    return flowDirection;
                }
            }
        }
        
        console.log('📊 No flow direction found in project data');
        return null;
    }
    
    function calculateFlowDirectionFromRoute() {
        console.log('🧮 Calculating flow direction from route geometry...');
        
        // Use KP points to determine flow direction
        if (allData && allData.length >= 2) {
            // Sort by KP to ensure proper order
            const sortedData = allData.sort((a, b) => parseFloat(a.KP) - parseFloat(b.KP));
            
            // Get start and end points
            const startPoint = sortedData[0];
            const endPoint = sortedData[sortedData.length - 1];
            
            if (startPoint.longitude && startPoint.latitude && 
                endPoint.longitude && endPoint.latitude) {
                
                // Calculate bearing from start to end (flow direction)
                const bearing = calculateBearing(
                    startPoint.latitude, startPoint.longitude,
                    endPoint.latitude, endPoint.longitude
                );
                
                console.log(`🧭 Calculated flow direction from route geometry: ${bearing.toFixed(1)}°`);
                console.log(`📍 Start: ${startPoint.latitude.toFixed(4)}, ${startPoint.longitude.toFixed(4)}`);
                console.log(`📍 End: ${endPoint.latitude.toFixed(4)}, ${endPoint.longitude.toFixed(4)}`);
                
                return bearing;
            }
        }
        
        // Try to use route GeoJSON if available
        if (window.routeGeoJSON && window.routeGeoJSON.features && window.routeGeoJSON.features.length > 0) {
            const feature = window.routeGeoJSON.features[0];
            if (feature.geometry && feature.geometry.coordinates) {
                const coords = feature.geometry.coordinates;
                if (coords.length >= 2) {
                    const start = coords[0];
                    const end = coords[coords.length - 1];
                    
                    const bearing = calculateBearing(start[1], start[0], end[1], end[0]);
                    console.log(`🧭 Calculated flow direction from GeoJSON: ${bearing.toFixed(1)}°`);
                    return bearing;
                }
            }
        }
        
        console.log('❌ Could not calculate flow direction from route geometry');
        return null;
    }
    
    function calculateBearing(lat1, lon1, lat2, lon2) {
        // Convert to radians
        const φ1 = lat1 * Math.PI / 180;
        const φ2 = lat2 * Math.PI / 180;
        const Δλ = (lon2 - lon1) * Math.PI / 180;
        
        // Calculate bearing
        const y = Math.sin(Δλ) * Math.cos(φ2);
        const x = Math.cos(φ1) * Math.sin(φ2) - Math.sin(φ1) * Math.cos(φ2) * Math.cos(Δλ);
        
        let bearing = Math.atan2(y, x) * 180 / Math.PI;
        
        // Normalize to 0-360°
        bearing = (bearing + 360) % 360;
        
        return bearing;
    }
    
    function applyMapRotation(flowDirection) {
        console.log(`🔄 Applying map rotation for flow direction: ${flowDirection}°`);
        
        const mapContainer = document.getElementById('pipeline-map');
        if (!mapContainer) {
            console.error('❌ Map container not found');
            return;
        }
        
        // Calculate rotation needed to make pipeline flow left-to-right
        // For left-to-right flow, we want the pipeline to point at 90° (east)
        // So we need to rotate the map by (90 - flowDirection) degrees
        let rotationAngle = 90 - flowDirection;
        
        // Normalize rotation angle
        rotationAngle = ((rotationAngle % 360) + 360) % 360;
        
        // Apply rotation
        mapContainer.style.transform = `rotate(${rotationAngle}deg)`;
        mapContainer.style.transformOrigin = 'center center';
        
        // Add rotation class for additional styling
        mapContainer.classList.add('map-rotated');
        
        console.log(`✅ Map rotated ${rotationAngle}° to align pipeline left-to-right`);
        console.log(`📊 Pipeline flow direction: ${flowDirection}° → Map rotation: ${rotationAngle}°`);
        
        // Store rotation info for other functions that might need it
        window.mapRotation = {
            flowDirection: flowDirection,
            rotationAngle: rotationAngle
        };
        
        // Update flow direction display in UI (if element exists)
        updateFlowDirectionDisplay(flowDirection, rotationAngle);
    }
    
    function updateFlowDirectionDisplay(flowDirection, rotationAngle) {
        // Create or update flow direction indicator
        let flowIndicator = document.getElementById('flow-direction-indicator');
        
        if (!flowIndicator) {
            // Create flow direction indicator
            flowIndicator = document.createElement('div');
            flowIndicator.id = 'flow-direction-indicator';
            flowIndicator.style.cssText = `
                position: absolute;
                top: 10px;
                left: 10px;
                background: rgba(0, 51, 102, 0.9);
                color: white;
                padding: 8px 12px;
                border-radius: 4px;
                font-size: 12px;
                font-weight: bold;
                z-index: 1000;
                box-shadow: 0 2px 4px rgba(0,0,0,0.3);
            `;
            
            const mapContainer = document.getElementById('pipeline-map');
            if (mapContainer) {
                mapContainer.style.position = 'relative';
                mapContainer.appendChild(flowIndicator);
            }
        }
        
        // Convert flow direction to compass direction
        const compassDirection = getCompassDirection(flowDirection);
        
        flowIndicator.innerHTML = `
            <div>Flow: ${compassDirection}</div>
            <div style="font-size: 10px; opacity: 0.8;">${flowDirection.toFixed(1)}° → ${rotationAngle.toFixed(1)}° rotation</div>
        `;
        
        console.log(`🧭 Flow direction display updated: ${compassDirection} (${flowDirection.toFixed(1)}°)`);
    }
    
    function getCompassDirection(degrees) {
        const directions = [
            'N', 'NNE', 'NE', 'ENE',
            'E', 'ESE', 'SE', 'SSE',
            'S', 'SSW', 'SW', 'WSW',
            'W', 'WNW', 'NW', 'NNW'
        ];
        
        const index = Math.round(degrees / 22.5) % 16;
        return directions[index];
    }
    
    function addTestLine() {
        console.log('🗺 Adding test line to verify shapefile layer...');
        
        try {
            // Create test line coordinates in OpenLayers format
            const testCoords = [
                ol.proj.fromLonLat([-122.5, 54.15]),  // Start point
                ol.proj.fromLonLat([-121.5, 54.25])   // End point
            ];
            
            // Create line geometry
            const lineGeometry = new ol.geom.LineString(testCoords);
            
            // Create feature
            const testFeature = new ol.Feature({
                geometry: lineGeometry,
                name: 'Test Line'
            });
            
            // Create style for test line
            const testStyle = new ol.style.Style({
                stroke: new ol.style.Stroke({
                    color: '#FF0000',
                    width: 6,
                    lineDash: [20, 10]
                })
            });
            
            testFeature.setStyle(testStyle);
            
            // Add to shapefile layer source
            if (window.shapefileLayer && window.shapefileLayer.getSource) {
                window.shapefileLayer.getSource().addFeature(testFeature);
                console.log('✅ Test line added to shapefile layer');
            } else {
                console.warn('⚠️ Shapefile layer not available, adding to vector source');
                vectorSource.addFeature(testFeature);
            }
            
            console.log('✅ Test line added successfully');
            
        } catch (error) {
            console.error('❌ Error adding test line:', error);
        }
    }
    
    function loadKmlCenterline() {
        console.log('🎯 Loading KML centerline from Pipeline_CL.kml...');
        
        // Load the KML file
        fetch('data/Pipeline_CL.kml')
            .then(response => {
                if (!response.ok) {
                    throw new Error(`HTTP error! status: ${response.status}`);
                }
                return response.text();
            })
            .then(kmlText => {
                console.log('🎯 KML file loaded successfully, size:', kmlText.length);
                console.log('First 500 chars of KML:', kmlText.substring(0, 500));
                
                // Parse KML using DOMParser
                const parser = new DOMParser();
                const kmlDoc = parser.parseFromString(kmlText, 'text/xml');
                
                // Check for parsing errors
                const parseError = kmlDoc.getElementsByTagName('parsererror')[0];
                if (parseError) {
                    console.error('❌ KML parsing error:', parseError.textContent);
                    return;
                }
                
                // Extract placemarks (features) from KML
                const placemarks = kmlDoc.getElementsByTagName('Placemark');
                console.log(`🔍 Found ${placemarks.length} placemarks in KML`);
                
                // Process each placemark
                for (let i = 0; i < placemarks.length; i++) {
                    const placemark = placemarks[i];
                    processKmlPlacemark(placemark);
                }
                
                console.log('KML centerline processing completed');
                console.log('Available routes in KML:', Object.keys(kmlCenterlines));
                
                // Show centerlines for the currently selected route
                console.log('🎯 Calling updateKmlCenterlineVisibility after KML processing...');
                updateKmlCenterlineVisibility();
                
                // Also log the total number of centerlines created
                let totalCenterlines = 0;
                Object.values(kmlCenterlines).forEach(routeLines => {
                    totalCenterlines += routeLines.length;
                });
                console.log(`📊 Total centerlines created: ${totalCenterlines}`);
            })
            .catch(error => {
                console.error('❌ Error loading KML file:', error);
                console.log('KML loading failed - adding fallback centerline');
                
                // KML loading error - logged to console only
                
                console.log('KML loading failed - no fallback line will be added');
            });
    }
    
    function addFallbackLine() {
        console.log('🔄 Adding fallback pipeline line...');
        
        // Add a manual pipeline line based on approximate route coordinates
        const fallbackCoords = [
            [54.18, -122.4],
            [54.20, -122.2],
            [54.22, -122.0],
            [54.24, -121.8],
            [54.26, -121.6]
        ];
        
        // Convert to OpenLayers format
        const olCoords = fallbackCoords.map(([lat, lng]) => ol.proj.fromLonLat([lng, lat]));
        
        // Create line geometry
        const lineGeometry = new ol.geom.LineString(olCoords);
        
        // Create feature
        const fallbackFeature = new ol.Feature({
            geometry: lineGeometry,
            name: 'Fallback Pipeline',
            type: 'fallback-line'
        });
        
        // Create style
        const fallbackStyle = new ol.style.Style({
            stroke: new ol.style.Stroke({
                color: '#003366',
                width: 4,
                lineDash: [15, 10]
            })
        });
        
        fallbackFeature.setStyle(fallbackStyle);
        
        // Add to shapefile layer
        if (window.shapefileLayer && window.shapefileLayer.getSource) {
            window.shapefileLayer.getSource().addFeature(fallbackFeature);
        }
        
        console.log('✅ Fallback pipeline line added');
    }
    
    function processKmlPlacemark(placemark) {
        // Extract route option from description or name
        let routeOption = 'Option 1'; // Default
        
        // Try to get route option from description (CDATA section)
        const descriptionElement = placemark.getElementsByTagName('description')[0];
        if (descriptionElement) {
            const descText = descriptionElement.textContent;
            // Look for Route_Opti = Option X pattern in the description
            const routeMatch = descText.match(/Route_Opti.*?=.*?(Option \d+)/i);
            if (routeMatch) {
                routeOption = routeMatch[1];
                console.log(`Found route option in description: ${routeOption}`);
            }
        }
        
        // Try to get route option from name if not found in description
        const nameElement = placemark.getElementsByTagName('name')[0];
        if (nameElement) {
            const nameText = nameElement.textContent;
            console.log(`Processing placemark: ${nameText}`);
            
            // Map specific names to route options
            if (nameText.includes('Original_Route') || nameText.includes('Option_1')) {
                routeOption = 'Option 1';
            } else if (nameText.includes('Option_2')) {
                routeOption = 'Option 2';
            } else if (nameText.includes('Option_3')) {
                routeOption = 'Option 3';
            }
        }
        
        // Extract coordinates from LineString
        const lineString = placemark.getElementsByTagName('LineString')[0];
        if (lineString) {
            const coordinates = lineString.getElementsByTagName('coordinates')[0];
            if (coordinates) {
                const coordText = coordinates.textContent.trim();
                // Split by whitespace and newlines
                const coordPairs = coordText.split(/[\s\n]+/).filter(pair => pair.trim().length > 0);
                
                const latLngs = [];
                let validCoords = 0;
                let invalidCoords = 0;
                
                coordPairs.forEach((pair, index) => {
                    const coords = pair.split(',');
                    if (coords.length >= 2) {
                        const lng = parseFloat(coords[0]);
                        const lat = parseFloat(coords[1]);
                        
                        // Validate coordinates are in reasonable range for this area
                        // More lenient validation for Northern BC/Alberta pipeline area
                        if (!isNaN(lat) && !isNaN(lng) && 
                            lat > 48 && lat < 62 &&  // Expanded latitude range
                            lng > -135 && lng < -110 && // Expanded longitude range
                            lat !== 0 && lng !== 0) { // Skip obviously corrupted coordinates
                            
                            latLngs.push([lat, lng]);
                            validCoords++;
                            
                            // Log first few coordinates to verify
                            if (index < 3) {
                                console.log(`✅ KML coord ${index}: lat=${lat.toFixed(6)}, lng=${lng.toFixed(6)}`);
                            }
                        } else {
                            invalidCoords++;
                            if (index < 5) { // Log first few invalid coords for debugging
                                console.warn(`❌ Invalid coord ${index}: lat=${lat}, lng=${lng} (out of expected range or corrupted)`);
                            }
                            
                            // Skip corrupted coordinates but continue processing
                            // This allows the rest of the centerline to be drawn
                        }
                    }
                });
                
                console.log(`Coordinate processing: ${validCoords} valid, ${invalidCoords} invalid out of ${coordPairs.length} total`);
                
                if (latLngs.length > 0) {
                    try {
                        // Convert coordinates to OpenLayers format
                        const olCoords = latLngs.map(([lat, lng]) => ol.proj.fromLonLat([lng, lat]));
                        
                        // Create line geometry
                        const lineGeometry = new ol.geom.LineString(olCoords);
                        
                        // Create feature
                        const feature = new ol.Feature({
                            geometry: lineGeometry,
                            routeOption: routeOption,
                            name: `Pipeline Centerline - ${routeOption}`,
                            type: 'kml-centerline',
                            pointCount: latLngs.length
                        });
                        
                        // Create style for the centerline
                        const color = routeColors[routeOption] || '#003366';
                        console.log(`Creating OpenLayers feature for ${routeOption} with ${latLngs.length} points, color: ${color}`);
                        
                        const lineStyle = new ol.style.Style({
                            stroke: new ol.style.Stroke({
                                color: color,
                                width: 4,
                                lineDash: [8, 4] // Dashed line to distinguish as background
                            })
                        });
                        
                        feature.setStyle(lineStyle);
                        
                        // Store centerline by route option
                        if (!kmlCenterlines[routeOption]) {
                            kmlCenterlines[routeOption] = [];
                        }
                        kmlCenterlines[routeOption].push(feature);
                        
                        console.log(`✅ Created and stored ${routeOption} centerline with ${latLngs.length} points`);
                        
                        // Calculate and log bounds for this centerline
                        const extent = lineGeometry.getExtent();
                        const [minX, minY, maxX, maxY] = extent;
                        const sw = ol.proj.toLonLat([minX, minY]);
                        const ne = ol.proj.toLonLat([maxX, maxY]);
                        console.log(`Centerline bounds: SW(${sw[1].toFixed(4)}, ${sw[0].toFixed(4)}) to NE(${ne[1].toFixed(4)}, ${ne[0].toFixed(4)})`);
                        
                        // Don't add immediately - let the visibility function handle it
                        console.log(`✅ Centerline created for ${routeOption}, will be added by visibility function`);
                        
                    } catch (error) {
                        console.error(`❌ Error creating OpenLayers feature for ${routeOption}:`, error);
                    }
                } else {
                    console.warn(`❌ No valid coordinates found for ${routeOption} centerline`);
                }
            }
        }
    }
    
    function updateKmlCenterlineVisibility() {
        const selectedRoute = routeSelection.value;
        console.log(`🎯 Updating KML centerline visibility for: ${selectedRoute}`);
        console.log('Available KML routes:', Object.keys(kmlCenterlines));
        
        // Clear ONLY the shapefile layer (centerlines only) - preserve KP markers
        console.log('🧹 Clearing shapefile layer (centerlines) - preserving KP markers...');
        
        if (window.shapefileLayer && window.shapefileLayer.getSource) {
            const shapefileSource = window.shapefileLayer.getSource();
            const currentFeatures = shapefileSource.getFeatures().length;
            console.log(`Shapefile layer before clear: ${currentFeatures} features`);
            
            shapefileSource.clear(); // Clear all features from shapefile layer
            
            console.log('✅ Shapefile layer cleared');
        }
        
        // Debug: Show what we're looking for vs what we have
        console.log(`🔍 Looking for route: "${selectedRoute}"`);
        console.log(`📋 Available KML routes:`, Object.keys(kmlCenterlines));
        
        if (selectedRoute && kmlCenterlines[selectedRoute]) {
            console.log(`✅ Found exact match for ${selectedRoute}`);
            
            // Add centerlines for the selected route with enhanced visibility
            kmlCenterlines[selectedRoute].forEach((feature, index) => {
                // Update the feature style for better visibility
                const color = routeColors[selectedRoute] || '#FF0000';
                const enhancedStyle = new ol.style.Style({
                    stroke: new ol.style.Stroke({
                        color: color,
                        width: 6,  // Thicker for better visibility
                        lineDash: [10, 5] // Clear dashed pattern
                    })
                });
                
                feature.setStyle(enhancedStyle);
                
                // Add to shapefile layer
                if (window.shapefileLayer && window.shapefileLayer.getSource) {
                    window.shapefileLayer.getSource().addFeature(feature);
                    console.log(`✅ Added centerline ${index + 1} for ${selectedRoute} to shapefile layer`);
                }
            });
            
            console.log(`✅ Showing ${kmlCenterlines[selectedRoute].length} centerline(s) for ${selectedRoute}`);
            
            // Fit map to the centerline bounds if this is the first time loading
            if (kmlCenterlines[selectedRoute].length > 0 && pipelineMap.getView().getZoom() <= 8) {
                const firstFeature = kmlCenterlines[selectedRoute][0];
                const extent = firstFeature.getGeometry().getExtent();
                
                // Add padding to the extent
                const padding = 1000; // meters
                const paddedExtent = [
                    extent[0] - padding,
                    extent[1] - padding,
                    extent[2] + padding,
                    extent[3] + padding
                ];
                
                pipelineMap.getView().fit(paddedExtent, {
                    maxZoom: 12 // Don't zoom in too close
                });
                
                console.log(`🗺️ Fitted map to ${selectedRoute} centerline bounds`);
            }
            
        } else if (selectedRoute) {
            console.log(`❌ No exact match for "${selectedRoute}"`);
            console.log(`🔍 Trying fuzzy matching...`);
            
            // Try to find a partial match
            let foundMatch = false;
            Object.entries(kmlCenterlines).forEach(([kmlRoute, centerlines]) => {
                if (kmlRoute.includes(selectedRoute) || selectedRoute.includes(kmlRoute)) {
                    console.log(`🎯 Found fuzzy match: "${kmlRoute}" for "${selectedRoute}"`);
                    
                    centerlines.forEach((feature, index) => {
                        const color = routeColors[selectedRoute] || '#003366';
                        const fuzzyStyle = new ol.style.Style({
                            stroke: new ol.style.Stroke({
                                color: color,
                                width: 5,
                                lineDash: [10, 5]
                            })
                        });
                        
                        feature.setStyle(fuzzyStyle);
                        
                        if (window.shapefileLayer && window.shapefileLayer.getSource) {
                            window.shapefileLayer.getSource().addFeature(feature);
                            console.log(`✅ Added fuzzy matched centerline ${index + 1} for ${kmlRoute} to map`);
                        }
                    });
                    foundMatch = true;
                }
            });
            
            if (!foundMatch) {
                console.log(`❌ No centerlines found for ${selectedRoute} (exact or fuzzy)`);
                
                // KML status - logged to console only
            }
        } else {
            // No route selected - show all available centerlines as reference
            if (Object.keys(kmlCenterlines).length > 0) {
                console.log('🔍 No route selected, showing all available centerlines as reference...');
                let totalCenterlines = 0;
                
                Object.entries(kmlCenterlines).forEach(([route, centerlines]) => {
                    centerlines.forEach(feature => {
                        // Make all centerlines more subtle when showing all
                        const subtleStyle = new ol.style.Style({
                            stroke: new ol.style.Stroke({
                                color: routeColors[route] || '#666666',
                                width: 3,
                                lineDash: [5, 8]
                            })
                        });
                        
                        feature.setStyle(subtleStyle);
                        
                        if (window.shapefileLayer && window.shapefileLayer.getSource) {
                            window.shapefileLayer.getSource().addFeature(feature);
                        }
                        totalCenterlines++;
                    });
                });
                
                console.log(`✅ Showing all ${totalCenterlines} centerlines as reference`);
            }
        }
        
        // Update the layer count in console
        if (window.shapefileLayer && window.shapefileLayer.getSource) {
            const featureCount = window.shapefileLayer.getSource().getFeatures().length;
            console.log(`Shapefile layer now contains ${featureCount} features`);
        }
    }
    
    function initializeKpRange() {
        console.log('Initializing KP range and analyzing route-specific ranges...');
        
        if (allData.length === 0) {
            console.warn('No data available for KP range initialization');
            return;
        }
        
        // Analyze KP ranges for each route option and spread combination for reporting purposes
        const routeKpRanges = {};
        const routeSpreadRanges = {};
        const routeOptions = [...new Set(allData.map(row => row.Route_Option))].filter(r => r);
        
        routeOptions.forEach(route => {
            const routeData = allData.filter(row => row.Route_Option === route);
            const kpValues = routeData.map(row => parseFloat(row.KP)).filter(kp => !isNaN(kp));
            
            if (kpValues.length > 0) {
                const minKp = Math.min(...kpValues);
                const maxKp = Math.max(...kpValues);
                routeKpRanges[route] = {
                    min: minKp,
                    max: maxKp,
                    count: kpValues.length,
                    formattedRange: `${formatKP(minKp)} to ${formatKP(maxKp)}`
                };
                console.log(`📊 ${route}: ${formatKP(minKp)} to ${formatKP(maxKp)} (${kpValues.length} points)`);
                
                // Analyze spread-specific ranges within this route
                const spreads = [...new Set(routeData.map(row => row.Spread_No))].filter(s => s);
                routeSpreadRanges[route] = {};
                
                spreads.forEach(spread => {
                    const spreadData = routeData.filter(row => row.Spread_No === spread);
                    const spreadKpValues = spreadData.map(row => parseFloat(row.KP)).filter(kp => !isNaN(kp));
                    
                    if (spreadKpValues.length > 0) {
                        const spreadMinKp = Math.min(...spreadKpValues);
                        const spreadMaxKp = Math.max(...spreadKpValues);
                        routeSpreadRanges[route][spread] = {
                            min: spreadMinKp,
                            max: spreadMaxKp,
                            count: spreadKpValues.length,
                            formattedRange: `${formatKP(spreadMinKp)} to ${formatKP(spreadMaxKp)}`
                        };
                        console.log(`   └─ ${spread}: ${formatKP(spreadMinKp)} to ${formatKP(spreadMaxKp)} (${spreadKpValues.length} points)`);
                    }
                });
            }
        });
        
        // Store for later use
        window.routeKpRanges = routeKpRanges;
        window.routeSpreadRanges = routeSpreadRanges;
        
        // Get all KP values from the entire dataset for initial slider setup
        const allKpValues = allData.map(row => parseFloat(row.KP)).filter(kp => !isNaN(kp));
        
        if (allKpValues.length > 0) {
            const minKp = Math.floor(Math.min(...allKpValues) / 10) * 10; // Round down to nearest 10
            const maxKp = Math.ceil(Math.max(...allKpValues) / 10) * 10;  // Round up to nearest 10
            
            console.log(`Global KP range: ${formatKP(minKp)} to ${formatKP(maxKp)}`);
            console.log('📋 Route-specific KP ranges available for filtering:');
            Object.entries(routeKpRanges).forEach(([route, range]) => {
                console.log(`   ${route}: ${range.formattedRange} (${range.count} data points)`);
            });
            
            // Update slider attributes with global range initially
            kpStartSlider.min = minKp;
            kpStartSlider.max = maxKp;
            kpEndSlider.min = minKp;
            kpEndSlider.max = maxKp;
            
            // Set initial values to show full range
            kpStartSlider.value = minKp;
            kpEndSlider.value = maxKp;
            
            // Update display
            updateSliderDisplay();
            
            console.log(`✅ KP sliders initialized with global range: ${formatKP(minKp)} to ${formatKP(maxKp)}`);
            console.log('🔄 KP ranges will adjust automatically when route options are selected');
        }
    }
    
    function updatePipelineMap(filteredData) {
        console.log('updatePipelineMap called with', filteredData ? filteredData.length : 0, 'data points');
        
        if (!pipelineMap) {
            console.error('Pipeline map not initialized!');
            return;
        }
        
        if (!filteredData || filteredData.length === 0) {
            console.log('No filtered data to display on map');
            return;
        }
        
        // Clear existing KP markers and pipeline data (but preserve centerlines)
        console.log('🧹 Clearing KP markers and pipeline data (preserving centerlines)...');
        
        // Clear vector layer (pipeline data)
        if (vectorSource) {
            vectorSource.clear();
        }
        
        // Clear KP markers layer
        if (window.kpMarkersLayer && window.kpMarkersLayer.getSource) {
            window.kpMarkersLayer.getSource().clear();
        }
        
        console.log('✅ KP layers cleared, centerlines preserved');
        
        // Get ALL data for the selected route to draw complete pipeline
        const selectedRoute = routeSelection.value;
        const selectedSpread = spreadNo.value;
        
        // Filter all data by route and spread (but not KP range) for the complete pipeline
        const routeData = allData.filter(row => {
            const matchesRoute = row.Route_Option === selectedRoute;
            const matchesSpread = !selectedSpread || row.Spread_No === selectedSpread;
            return matchesRoute && matchesSpread;
        });
        
        // Sort all route data by KP to ensure proper line order
        const sortedRouteData = routeData.sort((a, b) => parseFloat(a.KP) - parseFloat(b.KP));
        
        console.log(`Total route data points: ${routeData.length} for ${selectedRoute}${selectedSpread ? ' / ' + selectedSpread : ''}`);
        if (routeData.length > 0) {
            const firstKp = parseFloat(sortedRouteData[0].KP);
            const lastKp = parseFloat(sortedRouteData[sortedRouteData.length - 1].KP);
            console.log(`KP range in data: ${formatKP(firstKp)} to ${formatKP(lastKp)}`);
            console.log(`Current KP slider range: ${formatKP(kpStartSlider.value)} to ${formatKP(kpEndSlider.value)}`);
            
            // Show some sample KP values to understand the data spacing
            console.log('Sample KP values in route data:');
            for (let i = 0; i < Math.min(10, sortedRouteData.length); i++) {
                console.log(`  ${i}: KP=${formatKP(sortedRouteData[i].KP)}`);
            }
        }
        
        // Process coordinates for both centerline (if shapefile failed) and KP markers
        const allCoordinates = [];
        const allKpMarkers = [];
        
        console.log('Processing coordinates for KP markers and potential fallback centerline');
        
        // Debug: Log first few rows to see what data we have
        if (sortedRouteData.length > 0) {
            console.log('📊 Sample data structure:', {
                firstRow: sortedRouteData[0],
                availableFields: Object.keys(sortedRouteData[0]),
                totalRows: sortedRouteData.length
            });
        }
        
        // Process route data - use available coordinate fields from API data
        sortedRouteData.forEach((row, index) => {
            // Try to get coordinates from different possible field names
            let lat, lng, kp;
            
            // From API data (KP points)
            if (row.latitude && row.longitude) {
                lat = parseFloat(row.latitude);
                lng = parseFloat(row.longitude);
                kp = parseFloat(row.KP);
            }
            // API data should always provide latitude/longitude
            // If no coordinates available, skip this point
            else {
                // Only log first few missing coordinate warnings to avoid spam
                if (index < 5) {
                    console.warn(`No valid coordinates found in row ${index}:`, {
                        latitude: row.latitude,
                        longitude: row.longitude,
                        KP: row.KP
                    });
                }
                return; // Skip this point
            }
            
            // Include every point for now (we can optimize later)
            const isFirstPoint = index === 0;
            const isLastPoint = index === sortedRouteData.length - 1;
            const isRegularPoint = index % 5 === 0; // Every 5th point for smoother lines
            
            const shouldInclude = isFirstPoint || isLastPoint || isRegularPoint;
            
            if (!isNaN(lat) && !isNaN(lng) && !isNaN(kp) && shouldInclude) {
                // More lenient coordinate validation - check if coordinates are reasonable
                // Allow for potential coordinate system issues
                const isValidLat = lat >= -90 && lat <= 90;
                const isValidLng = lng >= -180 && lng <= 180;
                
                if (isValidLat && isValidLng) {
                    // Check if coordinates are in a reasonable range for North America
                    // Expanded range to be more inclusive
                    const inNorthAmerica = (lat > 40 && lat < 70) && (lng > -140 && lng < -100);
                    
                    if (inNorthAmerica) {
                        allCoordinates.push([lat, lng]);
                        
                        allKpMarkers.push({
                            coords: [lat, lng],
                            kp: kp,
                            formattedKp: formatKP(kp)
                        });
                        
                        // Log first few successful conversions
                        if (allCoordinates.length <= 5) {
                            console.log(`✅ Added point ${allCoordinates.length}: (${lat.toFixed(6)}, ${lng.toFixed(6)}) KP=${formatKP(kp)}`);
                        }
                    } else {
                        // Log but don't spam console - only log first few
                        if (allCoordinates.length < 3) {
                            console.warn(`⚠️ Coordinates outside North America: lat=${lat.toFixed(6)}, lng=${lng.toFixed(6)}`);
                        }
                    }
                } else {
                    // Log invalid coordinates but don't spam
                    if (allCoordinates.length < 3) {
                        console.warn(`❌ Invalid coordinates: lat=${lat}, lng=${lng}`);
                    }
                }
            }
        });
        
        // For KP range markers, we'll use the allKpMarkers and filter by KP range in the zoom function
        // This way we show the complete pipeline but only markers in the selected range
        
        console.log(`Processed ${allCoordinates.length} key coordinates from ${sortedRouteData.length} total data points using azimuth filtering`);
        console.log(`Compression ratio: ${((allCoordinates.length / sortedRouteData.length) * 100).toFixed(1)}% of original points used`);
        
        if (allCoordinates.length === 0) {
            console.error('❌ NO VALID COORDINATES FOUND from KP data!');
            console.log('Debug info:');
            console.log('- sortedRouteData length:', sortedRouteData.length);
            console.log('- Sample raw coordinates:', sortedRouteData.slice(0, 3).map(row => ({
                latitude: row.latitude, 
                longitude: row.longitude, 
                X: row.X, 
                Y: row.Y, 
                KP: row.KP
            })));
            
            // Try to use route GeoJSON as fallback
            if (window.routeGeoJSON && window.routeGeoJSON.features && window.routeGeoJSON.features.length > 0) {
                console.log('🔄 Trying to use route GeoJSON as fallback...');
                const feature = window.routeGeoJSON.features[0];
                if (feature.geometry && feature.geometry.coordinates) {
                    const coords = feature.geometry.coordinates;
                    console.log(`📍 Found ${coords.length} coordinates in GeoJSON`);
                    
                    // Use every 10th coordinate to avoid too many points
                    for (let i = 0; i < coords.length; i += 10) {
                        const [lng, lat] = coords[i];
                        if (lat > 40 && lat < 70 && lng > -140 && lng < -100) {
                            allCoordinates.push([lat, lng]);
                            allKpMarkers.push({
                                coords: [lat, lng],
                                kp: i * 10, // Approximate KP
                                formattedKp: formatKP(i * 10)
                            });
                        }
                    }
                    console.log(`✅ Added ${allCoordinates.length} coordinates from GeoJSON fallback`);
                }
            }
            
            if (allCoordinates.length === 0) {
                console.error('❌ No coordinates available from any source!');
                console.log('🔄 Adding fallback test route for debugging...');
                
                // Add a simple test route in the expected area
                const fallbackCoords = [
                    [54.18, -126.8],
                    [54.19, -126.7],
                    [54.20, -126.6],
                    [54.21, -126.5],
                    [54.22, -126.4]
                ];
                
                fallbackCoords.forEach((coord, i) => {
                    allCoordinates.push(coord);
                    allKpMarkers.push({
                        coords: coord,
                        kp: i * 100,
                        formattedKp: formatKP(i * 100)
                    });
                });
                
                console.log(`✅ Added ${allCoordinates.length} fallback coordinates for testing`);
            }
        }
        
        if (allCoordinates.length > 0) {
            console.log(`Creating route line and KP markers from ${allCoordinates.length} coordinates`);
            
            // Create route line from coordinates
            addRouteLineToMap(allCoordinates, selectedRoute);
            
            // Store KP markers globally and add to map
            currentKpMarkers = allKpMarkers;
            addKpMarkersToMap(allKpMarkers);
            
            // Don't auto-zoom here - let the route selection handler do it
            // zoomToRouteExtent(allCoordinates);
            
            console.log('Route line and KP markers added to map');
        }
    }
    
    // Test line function removed - no longer needed
    
    function addRouteLineToMap(coordinates, routeName) {
        if (coordinates.length < 2) {
            console.warn('Not enough coordinates to create route line');
            return;
        }
        
        console.log(`🛤️ Creating route line for ${routeName} with ${coordinates.length} points`);
        
        // Convert coordinates to OpenLayers format
        const olCoords = coordinates.map(([lat, lng]) => ol.proj.fromLonLat([lng, lat]));
        
        // Create line geometry
        const lineGeometry = new ol.geom.LineString(olCoords);
        
        // Create feature for the route line
        const routeFeature = new ol.Feature({
            geometry: lineGeometry,
            routeName: routeName,
            type: 'route-line'
        });
        
        // Create style for the route line
        const routeColor = routeColors[routeName] || '#003366';
        const routeStyle = new ol.style.Style({
            stroke: new ol.style.Stroke({
                color: routeColor,
                width: 4,
                lineCap: 'round',
                lineJoin: 'round'
            })
        });
        
        routeFeature.setStyle(routeStyle);
        
        // Add to vector layer
        if (vectorSource) {
            vectorSource.addFeature(routeFeature);
            console.log(`✅ Added route line for ${routeName} to map`);
        }
    }
    
    function zoomToKpRange(coordinates, kpMarkers) {
        if (coordinates.length === 0) return;
        
        const startKp = parseFloat(kpStartSlider.value);
        const endKp = parseFloat(kpEndSlider.value);
        
        // Find coordinates that correspond to the KP range
        const rangeCoordinates = [];
        
        kpMarkers.forEach(marker => {
            if (marker.kp >= startKp && marker.kp <= endKp) {
                rangeCoordinates.push(marker.coords);
            }
        });
        
        if (rangeCoordinates.length > 0) {
            // Convert coordinates to OpenLayers format and create extent
            const olCoords = rangeCoordinates.map(([lat, lng]) => ol.proj.fromLonLat([lng, lat]));
            
            // Calculate extent from coordinates
            let extent = ol.extent.createEmpty();
            olCoords.forEach(coord => {
                extent = ol.extent.extend(extent, coord);
            });
            
            // Add padding to extent
            const padding = 1000; // meters
            extent = [
                extent[0] - padding,
                extent[1] - padding,
                extent[2] + padding,
                extent[3] + padding
            ];
            
            // Fit map to extent (with validation)
            if (extent && !ol.extent.isEmpty(extent)) {
                pipelineMap.getView().fit(extent, {
                    maxZoom: 16 // Prevent zooming in too close
                });
            } else {
                console.warn('⚠️ Empty extent, skipping map fit');
            }
            
            console.log(`Zoomed to KP range: ${formatKP(startKp)} - ${formatKP(endKp)} (${rangeCoordinates.length} points)`);
        } else {
            // Fallback: zoom to all coordinates if no points in range
            const allOlCoords = coordinates.map(([lat, lng]) => ol.proj.fromLonLat([lng, lat]));
            
            let extent = ol.extent.createEmpty();
            allOlCoords.forEach(coord => {
                extent = ol.extent.extend(extent, coord);
            });
            
            if (extent && !ol.extent.isEmpty(extent)) {
                pipelineMap.getView().fit(extent, {
                    padding: [50, 50, 50, 50]
                });
            } else {
                console.warn('⚠️ Empty fallback extent, using default view');
            }
            
            console.log('No coordinates in KP range, zoomed to full pipeline extent');
        }
    }
    
    function zoomToRouteExtent(coordinates) {
        if (coordinates.length === 0) return;
        
        console.log(`🗺️ Zooming to route extent with ${coordinates.length} coordinates...`);
        
        // Convert coordinates to OpenLayers format
        const olCoords = coordinates.map(([lat, lng]) => ol.proj.fromLonLat([lng, lat]));
        
        // Calculate extent from all coordinates
        let extent = ol.extent.createEmpty();
        olCoords.forEach(coord => {
            extent = ol.extent.extend(extent, coord);
        });
        
        // Add padding to extent (in meters)
        const padding = 2000; // 2km padding
        extent = [
            extent[0] - padding,
            extent[1] - padding,
            extent[2] + padding,
            extent[3] + padding
        ];
        
        // Fit map to extent with animation (with validation)
        if (extent && !ol.extent.isEmpty(extent)) {
            pipelineMap.getView().fit(extent, {
                duration: 1000, // 1 second animation
                maxZoom: 14 // Don't zoom in too close initially
            });
        } else {
            console.warn('⚠️ Empty route extent, skipping zoom animation');
        }
        
        console.log(`✅ Zoomed to route extent with 2km padding`);
    }
    
    function zoomToRouteUsingMapCoordinates(selectedRoute) {
        console.log(`🎯 Auto-zooming to route using map coordinate logic: ${selectedRoute}`);
        
        if (!pipelineMap) {
            console.warn('⚠️ Map not available for zoom');
            return;
        }
        
        // Use the EXACT same logic as updatePipelineMap to get route data
        const selectedSpread = spreadNo.value;
        
        // Filter all data by route and spread (same as updatePipelineMap)
        const routeData = allData.filter(row => {
            const matchesRoute = row.Route_Option === selectedRoute;
            const matchesSpread = !selectedSpread || row.Spread_No === selectedSpread;
            return matchesRoute && matchesSpread;
        });
        
        // Sort by KP (same as updatePipelineMap)
        const sortedRouteData = routeData.sort((a, b) => parseFloat(a.KP) - parseFloat(b.KP));
        
        console.log(`📍 Found ${sortedRouteData.length} points for zoom calculation`);
        
        if (sortedRouteData.length === 0) {
            console.warn('⚠️ No route data found for zoom');
            return;
        }
        
        // Extract coordinates using EXACT same logic as updatePipelineMap
        const coordinates = [];
        
        sortedRouteData.forEach((row, index) => {
            // EXACT same coordinate extraction as updatePipelineMap
            let lat, lng;
            
            // From API data (KP points) - same as updatePipelineMap
            if (row.latitude && row.longitude) {
                lat = parseFloat(row.latitude);
                lng = parseFloat(row.longitude);
                
                // Same validation as updatePipelineMap
                if (!isNaN(lat) && !isNaN(lng)) {
                    const isValidLat = lat >= -90 && lat <= 90;
                    const isValidLng = lng >= -180 && lng <= 180;
                    
                    if (isValidLat && isValidLng) {
                        // Sample every 10th point for efficiency
                        if (index % 10 === 0 || index === 0 || index === sortedRouteData.length - 1) {
                            coordinates.push([lng, lat]); // [lng, lat] for OpenLayers
                        }
                    }
                }
            }
        });
        
        console.log(`📍 Extracted ${coordinates.length} coordinates for zoom`);
        
        if (coordinates.length === 0) {
            console.warn('⚠️ No valid coordinates extracted for zoom');
            return;
        }
        
        // Convert to OpenLayers coordinates and calculate extent
        const olCoords = coordinates.map(([lng, lat]) => ol.proj.fromLonLat([lng, lat]));
        
        let extent = ol.extent.createEmpty();
        olCoords.forEach(coord => {
            extent = ol.extent.extend(extent, coord);
        });
        
        if (ol.extent.isEmpty(extent)) {
            console.warn('⚠️ Calculated extent is empty');
            return;
        }
        
        console.log('📐 Calculated extent for zoom:', extent);
        
        // Add padding for better viewing
        const padding = 2000; // 2km padding
        const paddedExtent = [
            extent[0] - padding,
            extent[1] - padding,
            extent[2] + padding,
            extent[3] + padding
        ];
        
        // Zoom to route with smooth animation
        try {
            pipelineMap.getView().fit(paddedExtent, {
                duration: 1200, // 1.2 second smooth animation
                maxZoom: 15, // Good detail level
                padding: [20, 20, 20, 20] // UI padding
            });
            
            console.log(`✅ Successfully auto-zoomed to ${selectedRoute} with ${coordinates.length} coordinate points`);
        } catch (error) {
            console.error('❌ Error during zoom fit:', error);
        }
    }
    
    function zoomToSelectedRoute(routeData) {
        console.log('🎯 zoomToSelectedRoute called with:', {
            mapExists: !!pipelineMap,
            dataExists: !!routeData,
            dataLength: routeData ? routeData.length : 0,
            sampleData: routeData ? routeData[0] : null
        });
        
        if (!pipelineMap || !routeData || routeData.length === 0) {
            console.warn('⚠️ Cannot zoom to route: missing map or route data');
            return;
        }
        
        console.log(`🎯 Auto-zooming to selected route with ${routeData.length} points...`);
        console.log('📊 First data point structure:', routeData[0]);
        
        // Debug: Check what coordinate fields are available
        const firstPoint = routeData[0];
        console.log('🔍 Available coordinate fields:', {
            latitude: firstPoint.latitude,
            longitude: firstPoint.longitude,
            lat: firstPoint.lat,
            lng: firstPoint.lng,
            allKeys: Object.keys(firstPoint)
        });
        
        // Since routes always have coordinates, find the KP range and use existing coordinates
        const kpValues = routeData.map(row => parseFloat(row.KP)).filter(kp => !isNaN(kp));
        
        if (kpValues.length === 0) {
            console.warn('⚠️ No valid KP values found for zoom calculation');
            return;
        }
        
        // Get KP range
        const minKp = Math.min(...kpValues);
        const maxKp = Math.max(...kpValues);
        
        console.log(`📏 Route KP range: ${formatKP(minKp)} to ${formatKP(maxKp)}`);
        
        // Get coordinates from points within the KP range (use a sample for efficiency)
        const coordinates = [];
        let coordsFound = 0;
        let coordsMissing = 0;
        
        // Check every point to see coordinate availability
        routeData.forEach((row, index) => {
            if (row.latitude && row.longitude) {
                const lat = parseFloat(row.latitude);
                const lng = parseFloat(row.longitude);
                
                if (!isNaN(lat) && !isNaN(lng) && 
                    lat >= -90 && lat <= 90 && 
                    lng >= -180 && lng <= 180) {
                    coordinates.push([lng, lat]); // [lng, lat] for OpenLayers
                    coordsFound++;
                } else {
                    if (index < 3) console.log(`⚠️ Invalid coords at ${index}: lat=${lat}, lng=${lng}`);
                    coordsMissing++;
                }
            } else {
                if (index < 3) console.log(`⚠️ Missing coords at ${index}:`, {
                    latitude: row.latitude,
                    longitude: row.longitude
                });
                coordsMissing++;
            }
        });
        
        console.log(`📍 Coordinate check: ${coordsFound} found, ${coordsMissing} missing`);
        
        if (coordinates.length === 0) {
            console.warn('⚠️ No valid coordinates found in route data');
            console.log('🔍 Trying alternative approach - using all route data for full pipeline...');
            
            // Alternative: Get ALL route data (not just filtered) and try again
            const selectedRoute = routeSelection.value;
            const allRouteData = allData.filter(row => row.Route_Option === selectedRoute);
            console.log(`🔄 Trying with all route data: ${allRouteData.length} points`);
            
            if (allRouteData.length > 0) {
                allRouteData.forEach((row, index) => {
                    if (row.latitude && row.longitude && index % 10 === 0) { // Every 10th point
                        const lat = parseFloat(row.latitude);
                        const lng = parseFloat(row.longitude);
                        
                        if (!isNaN(lat) && !isNaN(lng) && 
                            lat >= -90 && lat <= 90 && 
                            lng >= -180 && lng <= 180) {
                            coordinates.push([lng, lat]);
                        }
                    }
                });
                console.log(`📍 Alternative approach found ${coordinates.length} coordinates`);
            }
            
            if (coordinates.length === 0) {
                console.error('❌ Still no coordinates found, cannot zoom');
                return;
            }
        }
        
        console.log(`📍 Using ${coordinates.length} coordinate points for extent calculation`);
        
        // Convert to OpenLayers coordinates and calculate extent
        const olCoords = coordinates.map(([lng, lat]) => ol.proj.fromLonLat([lng, lat]));
        
        let extent = ol.extent.createEmpty();
        olCoords.forEach(coord => {
            extent = ol.extent.extend(extent, coord);
        });
        
        console.log('📐 Calculated extent:', extent);
        
        if (ol.extent.isEmpty(extent)) {
            console.warn('⚠️ Calculated extent is empty');
            return;
        }
        
        // Add padding for better viewing (2km padding)
        const padding = 2000; // meters
        const paddedExtent = [
            extent[0] - padding,
            extent[1] - padding,
            extent[2] + padding,
            extent[3] + padding
        ];
        
        console.log('📐 Padded extent:', paddedExtent);
        
        // Zoom to route with smooth animation
        try {
            pipelineMap.getView().fit(paddedExtent, {
                duration: 1200, // 1.2 second smooth animation
                maxZoom: 15, // Good detail level for route viewing
                padding: [20, 20, 20, 20] // Additional UI padding
            });
            
            console.log(`✅ Auto-zoomed to route: ${formatKP(minKp)} - ${formatKP(maxKp)} with ${coordinates.length} points`);
        } catch (fitError) {
            console.error('❌ Error during map fit:', fitError);
        }
    }
    
    function addKpMarkersToMap(kpMarkers) {
        if (kpMarkers.length === 0) return;
        
        // Get current zoom level for dynamic spacing
        const currentZoom = pipelineMap.getView().getZoom();
        
        // Dynamic spacing based on zoom level - more conservative spacing
        let spacing; // in meters
        if (currentZoom < 8) {
            // Very low zoom - no markers for performance
            console.log(`🚫 Zoom too low (${currentZoom.toFixed(1)}), hiding all KP markers for performance`);
            return;
        } else if (currentZoom < 10) {
            spacing = 10000; // 10km spacing
        } else if (currentZoom < 12) {
            spacing = 5000; // 5km spacing
        } else if (currentZoom < 14) {
            spacing = 2000; // 2km spacing
        } else if (currentZoom < 16) {
            spacing = 1000; // 1km spacing
        } else {
            spacing = 250; // 250m spacing at high zoom (as requested)
        }
        
        console.log(`🔍 Current zoom: ${currentZoom.toFixed(1)}, using spacing: ${spacing}m`);
        
        // Filter KP markers by spacing
        const filteredMarkers = [];
        let lastKp = -Infinity;
        
        // Sort markers by KP value
        const sortedMarkers = [...kpMarkers].sort((a, b) => a.kp - b.kp);
        
        sortedMarkers.forEach(marker => {
            const kpDistance = Math.abs(marker.kp - lastKp);
            if (kpDistance >= spacing || filteredMarkers.length === 0) {
                filteredMarkers.push(marker);
                lastKp = marker.kp;
            }
        });
        
        console.log(`🔽 Filtered to ${filteredMarkers.length} KP markers from ${kpMarkers.length} total (spacing: ${spacing}m)`);
        
        // Limit maximum markers for performance
        const maxMarkers = 50;
        if (filteredMarkers.length > maxMarkers) {
            // Take every nth marker to stay under limit
            const step = Math.ceil(filteredMarkers.length / maxMarkers);
            const limitedMarkers = filteredMarkers.filter((_, index) => index % step === 0);
            console.log(`⚠️ Limited to ${limitedMarkers.length} markers for performance (max: ${maxMarkers})`);
            filteredMarkers.splice(0, filteredMarkers.length, ...limitedMarkers);
        }
        
        // Get the current route selection for marker color
        const selectedRoute = routeSelection.value;
        const markerColor = routeColors[selectedRoute] || '#FF0000'; // Red like other frontends
        
        // Create markers for filtered KP points
        filteredMarkers.forEach((marker, index) => {
            // Convert coordinates to OpenLayers format
            const [lat, lng] = marker.coords;
            const olCoord = ol.proj.fromLonLat([lng, lat]);
            
            // Create KP marker feature
            const markerFeature = new ol.Feature({
                geometry: new ol.geom.Point(olCoord),
                kp: marker.kp,
                formattedKp: marker.formattedKp,
                type: 'kp-marker'
            });
            
            // Create marker style (red circles like other frontends)
            const markerStyle = new ol.style.Style({
                image: new ol.style.Circle({
                    radius: 6,
                    fill: new ol.style.Fill({
                        color: markerColor
                    }),
                    stroke: new ol.style.Stroke({
                        color: '#FFFFFF', // White border
                        width: 2
                    })
                }),
                text: new ol.style.Text({
                    text: marker.formattedKp,
                    font: '11px Arial, sans-serif',
                    fill: new ol.style.Fill({
                        color: '#000'
                    }),
                    stroke: new ol.style.Stroke({
                        color: '#fff',
                        width: 3
                    }),
                    offsetY: -20 // Position label above marker
                })
            });
            
            markerFeature.setStyle(markerStyle);
            
            // Add to KP markers layer
            if (window.kpMarkersLayer && window.kpMarkersLayer.getSource) {
                window.kpMarkersLayer.getSource().addFeature(markerFeature);
            }
        });
        
        console.log(`✅ Created ${filteredMarkers.length} KP markers (spacing: ${spacing}m)`);
    }
    
    function updateKPMarkersForZoom() {
        // Re-create KP markers with current zoom level
        if (currentKpMarkers.length > 0) {
            // Clear existing KP markers
            if (window.kpMarkersLayer && window.kpMarkersLayer.getSource) {
                window.kpMarkersLayer.getSource().clear();
            }
            
            // Re-add markers with new zoom-based filtering
            addKpMarkersToMap(currentKpMarkers);
        }
    }
    
    function zoomToCoordinates(coordinates) {
        try {
            if (!coordinates || coordinates.length === 0) {
                console.warn('⚠️ No coordinates provided for zoom');
                return;
            }
            
            console.log(`🔍 Zooming to ${coordinates.length} coordinates...`);
            console.log('📍 Sample coordinates:', coordinates.slice(0, 3));
            
            if (!pipelineMap) {
                console.error('❌ Pipeline map not available');
                return;
            }
            
            if (!pipelineMap.getView) {
                console.error('❌ Map view not available');
                return;
            }
            
            // Convert coordinates to OpenLayers format
            console.log('🔍 Raw coordinates before conversion:', coordinates.slice(0, 3));
            
            const olCoords = coordinates.map((coord, index) => {
                // Handle different coordinate formats
                let lat, lng;
                
                if (Array.isArray(coord) && coord.length >= 2) {
                    // Coordinates are stored as [lat, lng] in markers
                    [lat, lng] = coord;
                } else if (coord && typeof coord === 'object' && coord.lat && coord.lng) {
                    // Handle object format {lat: x, lng: y}
                    lat = coord.lat;
                    lng = coord.lng;
                } else {
                    if (index < 5) {
                        console.warn(`⚠️ Invalid coordinate format at index ${index}:`, coord);
                    }
                    return null;
                }
                
                // Validate coordinate values
                if (isNaN(lat) || isNaN(lng) || lat === null || lng === null || lat === undefined || lng === undefined) {
                    if (index < 5) {
                        console.warn(`⚠️ Invalid coordinate values at index ${index}: lat=${lat}, lng=${lng}`);
                    }
                    return null;
                }
                
                // Check if coordinates are in reasonable range for the project area
                // Northern BC/Alberta: lat ~54°N, lng ~-126°W
                if (lat < 50 || lat > 60 || lng < -135 || lng > -110) {
                    if (index < 5) {
                        console.warn(`⚠️ Coordinate out of expected range at index ${index}: [${lat}, ${lng}]`);
                    }
                    return null;
                }
                
                try {
                    const converted = ol.proj.fromLonLat([lng, lat]); // Note: OpenLayers expects [lng, lat]
                    if (index < 3) {
                        console.log(`✅ Converted coordinate ${index}: [${lat}, ${lng}] -> [${converted[0].toFixed(2)}, ${converted[1].toFixed(2)}]`);
                    }
                    return converted;
                } catch (error) {
                    console.error(`❌ Error converting coordinate ${index}: [${lat}, ${lng}]`, error);
                    return null;
                }
            }).filter(coord => coord !== null);
            
            console.log(`📍 Converted ${olCoords.length} valid coordinates`);
            
            if (olCoords.length === 0) {
                console.error('❌ No valid coordinates after conversion');
                return;
            }
            
            // Calculate extent from coordinates using a more robust method
            console.log('📐 Calculating extent from coordinates...');
            
            // Use OpenLayers boundingExtent function for better reliability
            const extent = ol.extent.boundingExtent(olCoords);
            
            console.log('📐 Calculated extent:', extent);
            console.log('📐 Extent width:', (extent[2] - extent[0]).toFixed(2), 'meters');
            console.log('📐 Extent height:', (extent[3] - extent[1]).toFixed(2), 'meters');
            console.log('📐 Is extent empty?', ol.extent.isEmpty(extent));
            
            // Additional validation - check if extent has reasonable dimensions
            const extentWidth = extent[2] - extent[0];
            const extentHeight = extent[3] - extent[1];
            const isValidExtent = extentWidth > 0 && extentHeight > 0 && extentWidth < 1000000 && extentHeight < 1000000;
            
            // Check if extent is valid
            if (!ol.extent.isEmpty(extent) && isValidExtent) {
                console.log('✅ Valid extent calculated, proceeding with zoom');
                
                // Add padding to extent (in meters)
                const padding = 500; // 500m padding for KP range zoom
                const paddedExtent = [
                    extent[0] - padding,
                    extent[1] - padding,
                    extent[2] + padding,
                    extent[3] + padding
                ];
                
                console.log('📐 Padded extent:', paddedExtent);
                
                // Fit map to extent with animation
                pipelineMap.getView().fit(paddedExtent, {
                    duration: 800, // Smooth animation
                    maxZoom: 15, // Good zoom level for KP range viewing
                    padding: [20, 20, 20, 20] // Additional UI padding
                });
                
                console.log(`✅ Zoomed to coordinates with ${padding}m padding`);
            } else {
                console.error('❌ Invalid or empty extent calculated from coordinates');
                console.log('🔧 Attempting fallback zoom approach...');
                
                // Fallback: If extent is invalid, try using center coordinate approach
                if (olCoords.length > 0) {
                    console.log('🔧 Using center coordinate approach for fallback');
                    
                    // Calculate center point from all coordinates
                    const centerX = olCoords.reduce((sum, coord) => sum + coord[0], 0) / olCoords.length;
                    const centerY = olCoords.reduce((sum, coord) => sum + coord[1], 0) / olCoords.length;
                    const centerCoord = [centerX, centerY];
                    
                    console.log('🔧 Calculated center coordinate:', centerCoord);
                    
                    // Set view to center with appropriate zoom
                    pipelineMap.getView().animate({
                        center: centerCoord,
                        zoom: 13, // Good zoom level for KP range
                        duration: 800
                    });
                    
                    console.log('✅ Fallback zoom completed using center coordinate');
                }
            }
            
        } catch (error) {
            console.error('❌ Error in zoomToCoordinates:', error);
            console.error('Error stack:', error.stack);
        }
    }
    
    function updateMapForKpRange() {
        try {
            const timestamp = new Date().toLocaleTimeString();
            console.log(`🗺️ [${timestamp}] Updating map for KP range change...`);
            
            if (!pipelineMap || !currentKpMarkers || currentKpMarkers.length === 0) {
                console.warn('⚠️ Map or KP markers not available for range update');
                console.log('Debug info:', {
                    pipelineMap: !!pipelineMap,
                    currentKpMarkers: !!currentKpMarkers,
                    markersLength: currentKpMarkers ? currentKpMarkers.length : 0
                });
                return;
            }
            
            const startKp = parseFloat(kpStartSlider.value);
            const endKp = parseFloat(kpEndSlider.value);
            
            // Validate that we have valid KP values
            if (isNaN(startKp) || isNaN(endKp)) {
                console.error('❌ Invalid KP values:', { startKp, endKp });
                return;
            }
            
            console.log(`🎯 Updating map for KP range: ${formatKP(startKp)} to ${formatKP(endKp)}`);
            console.log(`📊 Slider values: startKp=${startKp}, endKp=${endKp}`);
            console.log(`📊 Total available markers: ${currentKpMarkers.length}`);
            console.log(`📊 Sample marker KP values:`, currentKpMarkers.slice(0, 5).map(m => ({kp: m.kp, formatted: m.formattedKp})));
            
            // Filter KP markers to the selected range
            const rangeMarkers = currentKpMarkers.filter(marker => {
                const inRange = marker.kp >= startKp && marker.kp <= endKp;
                if (!inRange && currentKpMarkers.indexOf(marker) < 3) {
                    console.log(`Marker KP ${marker.kp} not in range ${startKp}-${endKp}`);
                }
                return inRange;
            });
            
            console.log(`📍 Found ${rangeMarkers.length} KP markers in selected range`);
            
            if (rangeMarkers.length > 0) {
                // Clear existing KP markers
                if (window.kpMarkersLayer && window.kpMarkersLayer.getSource) {
                    window.kpMarkersLayer.getSource().clear();
                }
                
                // Add markers for the selected range only
                addKpMarkersToMap(rangeMarkers);
                
                // Zoom to the selected KP range coordinates
                const rangeCoordinates = rangeMarkers.map(marker => marker.coords);
                console.log(`🗺️ Attempting to zoom to ${rangeCoordinates.length} coordinates`);
                console.log('🔍 Sample range coordinates:', rangeCoordinates.slice(0, 3));
                console.log('🔍 Sample marker structure:', rangeMarkers.slice(0, 2));
                
                // Enhanced coordinate validation and debugging
                const validCoordinates = rangeCoordinates.filter((coord, index) => {
                    if (!coord) {
                        if (index < 3) console.log(`❌ Null coordinate at index ${index}`);
                        return false;
                    }
                    if (!Array.isArray(coord)) {
                        if (index < 3) console.log(`❌ Non-array coordinate at index ${index}:`, coord);
                        return false;
                    }
                    if (coord.length !== 2) {
                        if (index < 3) console.log(`❌ Invalid coordinate length at index ${index}:`, coord);
                        return false;
                    }
                    const [lat, lng] = coord;
                    if (isNaN(lat) || isNaN(lng)) {
                        if (index < 3) console.log(`❌ NaN coordinate at index ${index}: [${lat}, ${lng}]`);
                        return false;
                    }
                    // Check if coordinates are in expected range for Northern BC/Alberta
                    if (lat < 50 || lat > 60 || lng < -135 || lng > -110) {
                        if (index < 3) console.log(`❌ Out of range coordinate at index ${index}: [${lat}, ${lng}]`);
                        return false;
                    }
                    return true;
                });
                
                console.log(`🔍 Valid coordinates after filtering: ${validCoordinates.length}`);
                console.log('🔍 First few valid coordinates:', validCoordinates.slice(0, 3));
                
                if (validCoordinates.length > 0) {
                    console.log('🎯 Calling zoomToCoordinates with valid coordinates');
                    zoomToCoordinates(validCoordinates);
                } else {
                    console.error('❌ No valid coordinates found in markers');
                    console.log('🔧 Raw marker data for debugging:', rangeMarkers.slice(0, 3));
                }
                
                console.log(`✅ Map updated for KP range with ${rangeMarkers.length} markers`);
            } else {
                console.warn('⚠️ No KP markers found in selected range');
                console.log('Sample marker KPs:', currentKpMarkers.slice(0, 5).map(m => m.kp));
            }
            
        } catch (error) {
            console.error('❌ Error in updateMapForKpRange:', error);
            console.error('Error stack:', error.stack);
        }
    }

    // API Functions
    async function fetchProjects() {
        try {
            console.log('🔄 Fetching projects from API...');
            const response = await fetch(`${API_BASE_URL}/projects`);
            
            console.log('📊 Projects API response:', {
                status: response.status,
                statusText: response.statusText,
                ok: response.ok
            });
            
            if (!response.ok) {
                const errorText = await response.text();
                console.error('❌ Projects API error response:', errorText);
                throw new Error(`HTTP error! status: ${response.status} - ${errorText}`);
            }
            
            const projects = await response.json();
            console.log('✅ Projects loaded:', projects.length, 'projects');
            console.log('📋 Project details:', projects);
            
            if (projects.length === 0) {
                throw new Error('No projects found in database. Please add projects using the pipeline frontend.');
            }
            
            return projects;
        } catch (error) {
            console.error('❌ Error fetching projects:', error);
            throw error;
        }
    }

    async function fetchProjectRoutes(projectId) {
        try {
            console.log(`🔄 Fetching routes for project ${projectId}...`);
            const response = await fetch(`${API_BASE_URL}/projects/${projectId}/routes`);
            
            console.log('📊 Routes API response:', {
                status: response.status,
                statusText: response.statusText,
                ok: response.ok
            });
            
            if (!response.ok) {
                const errorText = await response.text();
                console.error('❌ Routes API error response:', errorText);
                throw new Error(`HTTP error! status: ${response.status} - ${errorText}`);
            }
            
            const data = await response.json();
            console.log('✅ Routes response data:', data);
            
            // Handle different response formats
            const routes = data.routes || data || [];
            console.log('✅ Routes loaded:', routes.length, 'routes');
            console.log('📋 Route details:', routes);
            
            if (routes.length === 0) {
                throw new Error(`No routes found for project ${projectId}. Please upload KML routes using the pipeline frontend.`);
            }
            
            return routes;
        } catch (error) {
            console.error('❌ Error fetching routes:', error);
            throw error;
        }
    }

    async function fetchRouteKPPoints(projectId, routeId) {
        try {
            console.log(`🔄 Fetching KP points for route ${routeId}...`);
            const response = await fetch(`${API_BASE_URL}/projects/${projectId}/routes/${routeId}/kp-points`);
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            const data = await response.json();
            console.log('✅ KP points loaded:', data.kp_points.length);
            return data.kp_points;
        } catch (error) {
            console.error('❌ Error fetching KP points:', error);
            throw error;
        }
    }

    async function fetchRouteGeoJSON(projectId) {
        try {
            console.log(`🔄 Fetching route GeoJSON for project ${projectId}...`);
            const response = await fetch(`${API_BASE_URL}/projects/${projectId}/routes/geojson`);
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            const geojson = await response.json();
            console.log('✅ Route GeoJSON loaded:', geojson.features.length, 'features');
            return geojson;
        } catch (error) {
            console.error('❌ Error fetching route GeoJSON:', error);
            throw error;
        }
    }

    // Test API connectivity first
    console.log('🧪 Testing API connectivity...');
    fetch(`${API_BASE_URL}/health`)
        .then(response => {
            console.log('API health check response:', response.status, response.statusText);
            if (response.ok) {
                console.log('✅ API is accessible');
                return response.json();
            } else {
                console.error('❌ API not accessible:', response.status);
                throw new Error(`API health check failed: ${response.status}`);
            }
        })
        .then(healthData => {
            console.log('API health data:', healthData);
        })
        .catch(error => {
            console.error('❌ API health check failed:', error);
        });

    // Load data from API
    async function loadDashboardData() {
        try {
            console.log('🔄 Starting to load dashboard data from API...');
            
            // Step 1: Load projects
            currentProjects = await fetchProjects();
            
            if (currentProjects.length === 0) {
                throw new Error('No projects found in database');
            }
            
            // For now, use the first project (you can add project selection later)
            const firstProject = currentProjects[0];
            selectedProjectId = firstProject.id;
            console.log(`📊 Using project: ${firstProject.project_name} (ID: ${selectedProjectId})`);
            
            // Step 2: Load routes for the selected project
            currentRoutes = await fetchProjectRoutes(selectedProjectId);
            
            if (currentRoutes.length === 0) {
                throw new Error(`No routes found for project ${firstProject.project_name}`);
            }
            
            // Step 3: Populate route dropdown with actual route names
            const routeOptions = currentRoutes.map(route => {
                return route.route_name || `Route ${route.id}`;
            });
            console.log('Route options found:', routeOptions);
            
            populateDropdown(routeSelection, routeOptions);
            
            // Step 4: Load KP points for ALL routes to enable proper route switching
            console.log('📍 Loading KP points for all routes...');
            allData = [];
            
            for (const route of currentRoutes) {
                try {
                    console.log(`📍 Loading KP points for route: ${route.route_name} (ID: ${route.id})`);
                    const kpPoints = await fetchRouteKPPoints(selectedProjectId, route.id);
                    
                    // Convert KP points to the format expected by the dashboard
                    const routeData = kpPoints.map(kp => ({
                        Route_Option: route.route_name || `Route ${route.id}`,
                        KP: kp.kp_value, // kp_value is already in meters from API
                        kp_formatted: kp.kp_formatted,
                        longitude: kp.longitude,
                        latitude: kp.latitude,
                        
                        // Vector analysis data (from pipeline_vector_analysis table)
                        azimuth_degrees: kp.azimuth_degrees,        // Pipeline direction (black line)
                        deflection_angle: kp.deflection_angle,     // Deflection angle numeric
                        area_hectares: kp.area_hectares,
                        
                        // Terrain analysis data (from pipeline_terrain_analysis table)
                        elevation_m: kp.elevation_m,               // Elevation numeric values
                        slope_degrees: kp.slope_degrees,           // Slope numeric values  
                        slope_aspect_degrees: kp.slope_aspect_degrees, // Slope aspect (red line)
                        
                        // Add placeholder values for missing data that dashboard expects
                        Spread_No: 'Spread 1',
                        Area_Ha: kp.area_hectares || 0,
                        Total_Est_Cost: 0,
                        Wolf_Occ: 0,
                        Moose_Occu: 0,
                        Caribou_Occupan: 0,
                        Grizz_Bear_Occupancy: 0,
                        barn_swall_occupancy: 0,
                        Warbler_Occupancy: 0,
                        Barrier_Pr: 0
                    }));
                    
                    allData = allData.concat(routeData);
                    console.log(`✅ Added ${routeData.length} points for ${route.route_name}, total: ${allData.length}`);
                    
                } catch (kpError) {
                    console.warn(`⚠️ Could not load KP points for route ${route.route_name}:`, kpError.message);
                }
            }
            
            console.log('✅ Loaded data for all routes:', allData.length, 'total points');
            
            // Set the first route as selected initially
            if (currentRoutes.length > 0) {
                selectedRouteId = currentRoutes[0].id;
                routeSelection.value = currentRoutes[0].route_name || `Route ${currentRoutes[0].id}`;
            }
            
            // Step 5: Initialize the map and UI
            initializeMap();
            
            // Set initial KP range based on loaded data
            if (allData.length > 0) {
                initializeKpRange();
                
                // Initialize with the first route's data instead of all data
                console.log('Initializing with first route data...');
                updateControls(); // This will set sliders to the selected route range
                
                // Force initial data display for the selected route
                const selectedRoute = routeSelection.value;
                const routeData = allData.filter(row => row.Route_Option === selectedRoute);
                console.log(`Forcing initial data summary update for ${selectedRoute}:`, routeData.length, 'points');
                updateDataSummary(routeData.slice(0, 100)); // Show first 100 rows of selected route
            } else {
                console.warn('⚠️ No data loaded, initializing with empty state');
                updateControls();
            }
            
            // Update dynamic summary after initial data loads
            setTimeout(() => {
                updateDynamicSummary();
            }, 300);
            
            // Step 6: Load route GeoJSON for map display
            try {
                const routeGeoJSON = await fetchRouteGeoJSON(selectedProjectId);
                console.log('🗺️ Route GeoJSON loaded, will be used for map display');
                // Store for map rendering
                window.routeGeoJSON = routeGeoJSON;
            } catch (geoError) {
                console.warn('⚠️ Could not load route GeoJSON:', geoError.message);
            }
            
            // Initialize map layers after a short delay
            setTimeout(() => {
                if (pipelineMap) {
                    console.log('Map ready, triggering data display...');
                    // Force update the pipeline map with current data
                    if (allData && allData.length > 0) {
                        console.log(`🗺️ Forcing pipeline map update with ${allData.length} data points`);
                        updatePipelineMap(allData);
                    } else {
                        console.warn('⚠️ No data available for map display');
                    }
                    
                    // Test line removed - no longer needed
                } else {
                    console.error('Map not ready!');
                }
            }, 1500);
            
        } catch (error) {
            console.error('❌ Error loading dashboard data:', error);
            
            // Show error message in the data summary
            const dataSummary = document.getElementById('data-summary');
            if (dataSummary) {
                dataSummary.innerHTML = `
                    <div class="error-message">
                        <strong>Error loading data from API:</strong><br>
                        ${error.message}<br><br>
                        <strong>Troubleshooting:</strong><br>
                        1. Make sure the API server is running on port 5001<br>
                        2. Check that the database contains project and route data<br>
                        3. Check browser console for more details<br>
                        4. Verify API endpoint: <a href="${API_BASE_URL}/health" target="_blank">${API_BASE_URL}/health</a>
                    </div>
                `;
            }
        }
    }
    
    // Start loading data
    loadDashboardData();
    
    // Data loading is now handled entirely through API calls above

    // Event listeners
    routeSelection.addEventListener('change', async () => {
        const selectedRoute = routeSelection.value;
        console.log('🔄 Route selection changed to:', selectedRoute);
        
        if (selectedRoute) {
            try {
                // Find the route ID for the selected route name
                const route = currentRoutes.find(r => (r.route_name || `Route ${r.id}`) === selectedRoute);
                if (route) {
                    selectedRouteId = route.id;
                    console.log(`Selected route ID: ${selectedRouteId}`);
                    
                    // Check if we already have data for this route in allData
                    const existingRouteData = allData.filter(row => row.Route_Option === selectedRoute);
                    console.log(`✅ Found existing data for ${selectedRoute}:`, existingRouteData.length, 'points');
                    
                    // Update controls and display (this will filter to the selected route)
                    updateControls(); // Reset sliders for new route
                    
                    // Update dynamic summary after route data loads
                    setTimeout(() => {
                        updateDynamicSummary();
                    }, 200);
                    
                    // Recalculate and apply map orientation for the new route
                    setTimeout(() => {
                        calculateAndApplyMapOrientation();
                        
                        // Update pipeline map with new route data
                        const routeData = allData.filter(row => row.Route_Option === selectedRoute);
                        if (routeData && routeData.length > 0) {
                            console.log(`🗺️ Updating pipeline map with ${routeData.length} data points for ${selectedRoute}`);
                            updatePipelineMap(routeData);
                            
                            // Auto-zoom to the selected route center using the same coordinates that work for the map
                            setTimeout(() => {
                                console.log('🎯 Attempting auto-zoom for route:', selectedRoute);
                                if (pipelineMap && pipelineMap.getView()) {
                                    // Use the same coordinate extraction logic as updatePipelineMap
                                    zoomToRouteUsingMapCoordinates(selectedRoute);
                                } else {
                                    console.warn('⚠️ Map not ready for auto-zoom, skipping');
                                }
                            }, 1000); // Increased delay to ensure map rendering is complete
                        }
                    }, 800);
                    
                } else {
                    console.error('Route not found:', selectedRoute);
                }
                
            } catch (error) {
                console.error('❌ Error loading route data:', error);
                updateControls();
            }
        }
    });
    
    spreadNo.addEventListener('change', updateDataDisplay);
    
    // Range slider event listeners
    // Shared function for slider updates to ensure consistent behavior
    function handleSliderChange(sliderName) {
        console.log(`🎯 ${sliderName} slider changed - triggering updates`);
        updateSliderDisplay();
        updateDataDisplay();
        
        // Update map view for new KP range with slight delay to ensure DOM updates complete
        setTimeout(() => {
            console.log(`🗺️ Triggering map update from ${sliderName} slider`);
            updateMapForKpRange();
        }, 150); // Slightly longer delay to ensure validation completes
    }
    
    kpStartSlider.addEventListener('input', () => {
        handleSliderChange('start');
    });
    
    kpEndSlider.addEventListener('input', () => {
        handleSliderChange('end');
    });
    
    // Initialize slider display
    updateSliderDisplay();
    
    document.getElementById('load-kml-btn')?.addEventListener('click', () => {
        console.log('🔧 Manual KML load triggered...');
        loadKmlCenterline();
    });
    
    document.getElementById('test-kml-btn')?.addEventListener('click', () => {
        console.log('🧪 Manual KML test triggered...');
        fetch('data/Pipeline_CL.kml')
            .then(response => {
                console.log('KML test result:', response.status, response.statusText);
                alert(`KML Test Result: ${response.status} ${response.statusText}`);
                return response.text();
            })
            .then(text => {
                console.log('KML file size:', text.length, 'characters');
                console.log('First 200 chars:', text.substring(0, 200));
            })
            .catch(error => {
                console.error('KML test error:', error);
                alert(`KML Test Error: ${error.message}`);
            });
    });
    
    document.getElementById('show-centerlines-btn')?.addEventListener('click', () => {
        console.log('🔧 Manual centerline visibility update triggered...');
        console.log('Current route selection:', routeSelection.value);
        console.log('Available KML centerlines:', Object.keys(kmlCenterlines));
        
        // Force clear and re-add centerlines
        console.log('🧹 Clearing all existing map layers...');
        
        // Clear OpenLayers vector sources
        if (vectorSource) {
            vectorSource.clear();
        }
        if (window.shapefileLayer && window.shapefileLayer.getSource) {
            window.shapefileLayer.getSource().clear();
        }
        if (window.kpMarkersLayer && window.kpMarkersLayer.getSource) {
            window.kpMarkersLayer.getSource().clear();
        }
        
        updateKmlCenterlineVisibility();
        
        // Also show layer count
        const featureCount = window.shapefileLayer && window.shapefileLayer.getSource ? 
                           window.shapefileLayer.getSource().getFeatures().length : 0;
        console.log(`Shapefile layer now has ${featureCount} features`);
        alert(`Centerline update triggered! Check console for details. Shapefile layer has ${featureCount} features.`);
    });
    
    document.getElementById('debug-centerlines-btn')?.addEventListener('click', () => {
        console.log('🔍 DEBUG: Comprehensive centerline analysis...');
        console.log('Available KML centerlines:', Object.keys(kmlCenterlines));
        console.log('Current route selection:', routeSelection.value);
        
        // Check if centerlines exist for current route
        const currentRoute = routeSelection.value;
        if (currentRoute && kmlCenterlines[currentRoute]) {
            console.log(`✅ Found ${kmlCenterlines[currentRoute].length} centerlines for ${currentRoute}`);
            
            // Force add each centerline with maximum visibility
            kmlCenterlines[currentRoute].forEach((feature, index) => {
                console.log(`🔴 FORCE ADDING centerline ${index + 1} with maximum visibility...`);
                
                // Set maximum visibility style
                const maxStyle = new ol.style.Style({
                    stroke: new ol.style.Stroke({
                        color: '#FF0000',
                        width: 10,
                        lineDash: [20, 10]
                    })
                });
                
                feature.setStyle(maxStyle);
                
                // Add to shapefile layer
                if (window.shapefileLayer && window.shapefileLayer.getSource) {
                    window.shapefileLayer.getSource().addFeature(feature);
                    console.log(`🔴 Centerline ${index + 1} force-added to map`);
                }
            });
            
            alert(`Force-added ${kmlCenterlines[currentRoute].length} centerlines with maximum visibility!`);
        } else {
            console.log(`❌ No centerlines found for route: ${currentRoute}`);
            alert(`No centerlines found for route: ${currentRoute}`);
        }
        
        // Also show layer counts
        const shapefileCount = window.shapefileLayer && window.shapefileLayer.getSource ? 
                              window.shapefileLayer.getSource().getFeatures().length : 0;
        const kpMarkersCount = window.kpMarkersLayer && window.kpMarkersLayer.getSource ? 
                              window.kpMarkersLayer.getSource().getFeatures().length : 0;
        const pipelineCount = vectorSource ? vectorSource.getFeatures().length : 0;
        
        console.log(`Layer counts: Shapefile=${shapefileCount}, KP Markers=${kpMarkersCount}, Pipeline=${pipelineCount}`);
        
        // Add a simple test line that should definitely be visible
        console.log('🧪 Adding simple test line for comparison...');
        
        const testCoords = [
            ol.proj.fromLonLat([-125.0, 54.0]),
            ol.proj.fromLonLat([-120.0, 54.5])
        ];
        
        const testGeometry = new ol.geom.LineString(testCoords);
        const testFeature = new ol.Feature({
            geometry: testGeometry,
            name: 'Simple Test Line',
            type: 'test-line'
        });
        
        const testStyle = new ol.style.Style({
            stroke: new ol.style.Stroke({
                color: '#00FF00',  // Bright green
                width: 8
            })
        });
        
        testFeature.setStyle(testStyle);
        
        if (vectorSource) {
            vectorSource.addFeature(testFeature);
            console.log('✅ Simple test line added to map');
        }
    });

    // Dynamic text boxes are now handled by updateHeaderSummary function
    
    // Weather Widget Functions
    function initializeWeatherWidget() {
        console.log('🌤️ Initializing weather widget for Smithers, BC...');
        fetchSmithersWeather();
        
        // Update weather every 30 minutes
        setInterval(fetchSmithersWeather, 30 * 60 * 1000);
    }
    
    async function fetchSmithersWeather() {
        try {
            console.log('🌤️ Fetching actual weather data for Smithers, BC from Environment Canada...');
            
            // Environment Canada RSS feed for Smithers, BC
            const smithersRSSUrl = 'https://weather.gc.ca/rss/city/bc-60_e.xml';
            
            // Use a CORS proxy to access the RSS feed
            const proxyUrl = `https://api.allorigins.win/get?url=${encodeURIComponent(smithersRSSUrl)}`;
            
            const response = await fetch(proxyUrl);
            if (!response.ok) {
                throw new Error(`Weather API error: ${response.status}`);
            }
            
            const data = await response.json();
            
            // Validate response data
            if (!data || !data.contents) {
                throw new Error('Invalid weather API response format');
            }
            
            // Parse the XML content
            const parser = new DOMParser();
            const xmlDoc = parser.parseFromString(data.contents, 'text/xml');
            
            // Check for XML parsing errors
            const parseError = xmlDoc.getElementsByTagName('parsererror');
            if (parseError.length > 0) {
                throw new Error('Failed to parse weather XML data');
            }
            
            // Extract current conditions from the RSS feed
            const items = xmlDoc.getElementsByTagName('item');
            let currentConditions = null;
            
            // Look for current conditions item
            for (let i = 0; i < items.length; i++) {
                const title = items[i].getElementsByTagName('title')[0]?.textContent || '';
                if (title.includes('Current Conditions')) {
                    const description = items[i].getElementsByTagName('description')[0]?.textContent || '';
                    currentConditions = parseEnvironmentCanadaData(description);
                    break;
                }
            }
            
            if (currentConditions) {
                displayWeatherData(currentConditions);
            } else {
                // Fallback: try to get data from first weather item
                if (items.length > 0) {
                    const firstItem = items[0];
                    const title = firstItem.getElementsByTagName('title')[0]?.textContent || '';
                    const description = firstItem.getElementsByTagName('description')[0]?.textContent || '';
                    
                    const fallbackData = parseEnvironmentCanadaFallback(title, description);
                    displayWeatherData(fallbackData);
                } else {
                    throw new Error('No weather data found in RSS feed');
                }
            }
            
        } catch (error) {
            console.error('❌ Error fetching weather data:', error);
            console.log('🔄 Trying alternative weather source...');
            
            // Fallback to OpenWeatherMap with a demo key approach
            try {
                await fetchWeatherFallback();
            } catch (fallbackError) {
                console.error('❌ Fallback weather source also failed:', fallbackError);
                displayWeatherError();
            }
        }
    }
    
    function parseEnvironmentCanadaData(description) {
        console.log('📋 Parsing Environment Canada data:', description);
        
        // Parse temperature from description
        const tempMatch = description.match(/Temperature:\s*(-?\d+\.?\d*)\s*°?C/i) || 
                         description.match(/(-?\d+\.?\d*)\s*°C/);
        const temperature = tempMatch ? Math.round(parseFloat(tempMatch[1])) : null;
        
        // Parse condition
        let condition = 'Unknown';
        if (description.includes('Condition:')) {
            const conditionMatch = description.match(/Condition:\s*([^<\n]+)/i);
            condition = conditionMatch ? conditionMatch[1].trim() : condition;
        } else {
            // Try to extract condition from general description
            const conditions = ['Clear', 'Sunny', 'Cloudy', 'Overcast', 'Rain', 'Snow', 'Fog', 'Partly Cloudy', 'Mostly Cloudy'];
            for (const cond of conditions) {
                if (description.toLowerCase().includes(cond.toLowerCase())) {
                    condition = cond;
                    break;
                }
            }
        }
        
        return {
            temperature: temperature || '--',
            condition: condition,
            timestamp: new Date()
        };
    }
    
    function parseEnvironmentCanadaFallback(title, description) {
        console.log('📋 Parsing fallback weather data from title:', title);
        
        // Try to extract temperature from title or description
        const tempMatch = (title + ' ' + description).match(/(-?\d+)\s*°?C/);
        const temperature = tempMatch ? parseInt(tempMatch[1]) : null;
        
        // Extract condition from title
        let condition = 'Current Conditions';
        if (title.includes(':')) {
            condition = title.split(':')[1]?.trim() || condition;
        }
        
        return {
            temperature: temperature || '--',
            condition: condition,
            timestamp: new Date()
        };
    }
    
    async function fetchWeatherFallback() {
        console.log('🌤️ Using fallback weather service...');
        
        // Use wttr.in service as fallback - no API key required
        const fallbackUrl = 'https://wttr.in/Smithers,BC?format=j1';
        
        const response = await fetch(fallbackUrl);
        if (!response.ok) {
            throw new Error(`Fallback weather service error: ${response.status}`);
        }
        
        const data = await response.json();
        
        // Validate response structure
        if (!data || !data.current_condition || !Array.isArray(data.current_condition) || data.current_condition.length === 0) {
            throw new Error('Invalid fallback weather API response structure');
        }
        
        const current = data.current_condition[0];
        
        const weatherData = {
            temperature: parseInt(current.temp_C) || '--',
            condition: (current.weatherDesc && current.weatherDesc[0] && current.weatherDesc[0].value) || 'Unknown',
            timestamp: new Date()
        };
        
        console.log('✅ Fallback weather data retrieved:', weatherData);
        displayWeatherData(weatherData);
    }
    
    function displayWeatherData(weatherData) {
        const tempElement = document.getElementById('weather-temp');
        const conditionElement = document.getElementById('weather-condition');
        const updatedElement = document.getElementById('weather-updated');
        
        if (tempElement && conditionElement && updatedElement) {
            tempElement.textContent = `${weatherData.temperature}°C`;
            conditionElement.textContent = weatherData.condition;
            updatedElement.textContent = `Updated: ${weatherData.timestamp.toLocaleTimeString('en-US', { 
                hour: '2-digit', 
                minute: '2-digit' 
            })}`;
            
            console.log('✅ Weather data updated:', weatherData);
        }
    }
    
    function displayWeatherError() {
        const tempElement = document.getElementById('weather-temp');
        const conditionElement = document.getElementById('weather-condition');
        const updatedElement = document.getElementById('weather-updated');
        
        if (tempElement && conditionElement && updatedElement) {
            tempElement.textContent = '--°C';
            conditionElement.textContent = 'Data unavailable';
            updatedElement.textContent = 'Check connection';
        }
    }
});
