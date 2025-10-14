#!/usr/bin/env python3
"""
Add progress tracking API endpoint and update frontend with progress modal
"""

# First, let's add a progress tracking endpoint to the API
api_endpoint_code = '''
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
'''

print("📋 API Endpoint Code to Add to pipeline_project_api.py:")
print("=" * 60)
print(api_endpoint_code)
print("=" * 60)

# Now let's create the HTML/CSS/JS for the progress modal
progress_modal_code = '''
<!-- Add this CSS to the <style> section -->
<style>
/* Progress Modal Styles */
.progress-modal {
    display: none;
    position: fixed;
    z-index: 10000;
    left: 0;
    top: 0;
    width: 100%;
    height: 100%;
    background-color: rgba(0, 0, 0, 0.7);
    backdrop-filter: blur(5px);
}

.progress-modal-content {
    background-color: #ffffff;
    margin: 5% auto;
    padding: 0;
    border-radius: 12px;
    width: 90%;
    max-width: 600px;
    box-shadow: 0 20px 60px rgba(0, 0, 0, 0.3);
    animation: modalSlideIn 0.3s ease-out;
}

@keyframes modalSlideIn {
    from { transform: translateY(-50px); opacity: 0; }
    to { transform: translateY(0); opacity: 1; }
}

.progress-modal-header {
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    color: white;
    padding: 20px 25px;
    border-radius: 12px 12px 0 0;
    display: flex;
    justify-content: space-between;
    align-items: center;
}

.progress-modal-header h3 {
    margin: 0;
    font-size: 1.4em;
    font-weight: 600;
}

.progress-modal-body {
    padding: 25px;
    max-height: 70vh;
    overflow-y: auto;
}

.overall-progress {
    margin-bottom: 25px;
    text-align: center;
}

.overall-progress h4 {
    margin: 0 0 10px 0;
    color: #333;
    font-size: 1.2em;
}

.progress-bar-container {
    background-color: #f0f0f0;
    border-radius: 25px;
    height: 12px;
    margin: 10px 0;
    overflow: hidden;
    box-shadow: inset 0 2px 4px rgba(0,0,0,0.1);
}

.progress-bar {
    height: 100%;
    background: linear-gradient(90deg, #4CAF50, #45a049);
    border-radius: 25px;
    transition: width 0.5s ease-in-out;
    position: relative;
}

.progress-bar.processing {
    background: linear-gradient(90deg, #2196F3, #1976D2);
    animation: progressPulse 2s infinite;
}

@keyframes progressPulse {
    0%, 100% { opacity: 1; }
    50% { opacity: 0.7; }
}

.analysis-step {
    margin-bottom: 20px;
    padding: 15px;
    border: 1px solid #e0e0e0;
    border-radius: 8px;
    background-color: #fafafa;
}

.analysis-step.completed {
    background-color: #f1f8e9;
    border-color: #4CAF50;
}

.analysis-step.processing {
    background-color: #e3f2fd;
    border-color: #2196F3;
    animation: stepPulse 2s infinite;
}

.analysis-step.error {
    background-color: #ffebee;
    border-color: #f44336;
}

@keyframes stepPulse {
    0%, 100% { box-shadow: 0 0 0 0 rgba(33, 150, 243, 0.4); }
    50% { box-shadow: 0 0 0 8px rgba(33, 150, 243, 0); }
}

.step-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 8px;
}

.step-title {
    font-weight: 600;
    color: #333;
    display: flex;
    align-items: center;
}

.step-icon {
    margin-right: 8px;
    font-size: 1.2em;
}

.step-status {
    font-size: 0.9em;
    padding: 4px 8px;
    border-radius: 12px;
    font-weight: 500;
}

.step-status.completed { background-color: #4CAF50; color: white; }
.step-status.processing { background-color: #2196F3; color: white; }
.step-status.pending { background-color: #9E9E9E; color: white; }
.step-status.error { background-color: #f44336; color: white; }

.step-description {
    color: #666;
    font-size: 0.9em;
    margin-top: 5px;
}

.close-modal {
    background: none;
    border: none;
    color: white;
    font-size: 1.5em;
    cursor: pointer;
    padding: 5px;
    border-radius: 50%;
    width: 35px;
    height: 35px;
    display: flex;
    align-items: center;
    justify-content: center;
}

.close-modal:hover {
    background-color: rgba(255, 255, 255, 0.2);
}

.progress-percentage {
    font-weight: 600;
    color: #333;
    margin-top: 5px;
}
</style>

<!-- Add this HTML modal after the existing content -->
<div id="progressModal" class="progress-modal">
    <div class="progress-modal-content">
        <div class="progress-modal-header">
            <h3>🚀 Pipeline Analysis Progress</h3>
            <button class="close-modal" onclick="closeProgressModal()">&times;</button>
        </div>
        <div class="progress-modal-body">
            <div class="overall-progress">
                <h4>Overall Progress</h4>
                <div class="progress-bar-container">
                    <div id="overallProgressBar" class="progress-bar" style="width: 0%"></div>
                </div>
                <div id="overallProgressText" class="progress-percentage">0% Complete</div>
            </div>
            
            <div id="analysisSteps">
                <!-- Analysis steps will be populated here -->
            </div>
        </div>
    </div>
</div>
'''

print("📋 HTML/CSS Code to Add to Pipeline_Analysis_R1.html:")
print("=" * 60)
print(progress_modal_code)
print("=" * 60)

# JavaScript code for progress tracking
js_code = '''
// Add these JavaScript functions to the PipelineAnalysisApp class

showProgressModal() {
    document.getElementById('progressModal').style.display = 'block';
    this.initializeProgressSteps();
}

closeProgressModal() {
    document.getElementById('progressModal').style.display = 'none';
    if (this.progressInterval) {
        clearInterval(this.progressInterval);
        this.progressInterval = null;
    }
}

initializeProgressSteps() {
    const steps = [
        { id: 'sample_areas', title: 'Sample Area Generation', icon: '📐', description: 'Creating KP points and Voronoi polygons...' },
        { id: 'vector_analysis', title: 'Vector Analysis', icon: '🧭', description: 'Calculating azimuth and deflection angles...' },
        { id: 'terrain_analysis', title: 'Terrain Analysis', icon: '🏔️', description: 'Analyzing elevation, slope, and soil data...' },
        { id: 'vegetation_analysis', title: 'Vegetation Analysis', icon: '🌲', description: 'Processing NDVI and canopy data...' },
        { id: 'wildlife_analysis', title: 'Wildlife Analysis', icon: '🦌', description: 'Evaluating species occupancy models...' }
    ];
    
    const stepsContainer = document.getElementById('analysisSteps');
    stepsContainer.innerHTML = steps.map(step => `
        <div id="step-${step.id}" class="analysis-step pending">
            <div class="step-header">
                <div class="step-title">
                    <span class="step-icon">${step.icon}</span>
                    ${step.title}
                </div>
                <span class="step-status pending">Pending</span>
            </div>
            <div class="progress-bar-container">
                <div id="progress-${step.id}" class="progress-bar" style="width: 0%"></div>
            </div>
            <div class="step-description">${step.description}</div>
        </div>
    `).join('');
}

startProgressTracking(projectId, routeId) {
    this.showProgressModal();
    
    this.progressInterval = setInterval(async () => {
        try {
            const response = await fetch(`${this.apiBaseUrl}/projects/${projectId}/routes/${routeId}/analysis-progress`);
            const progress = await response.json();
            
            this.updateProgressDisplay(progress);
            
            if (progress.is_complete || progress.has_errors) {
                clearInterval(this.progressInterval);
                this.progressInterval = null;
                
                setTimeout(() => {
                    this.closeProgressModal();
                }, 3000); // Auto-close after 3 seconds when complete
            }
        } catch (error) {
            console.error('Progress tracking error:', error);
        }
    }, 1000); // Update every second
}

updateProgressDisplay(progress) {
    // Update overall progress
    const overallBar = document.getElementById('overallProgressBar');
    const overallText = document.getElementById('overallProgressText');
    
    overallBar.style.width = `${progress.overall_progress}%`;
    overallText.textContent = `${Math.round(progress.overall_progress)}% Complete (${progress.completed_analyses}/${progress.total_analyses} analyses)`;
    
    if (progress.overall_progress > 0 && progress.overall_progress < 100) {
        overallBar.classList.add('processing');
    } else {
        overallBar.classList.remove('processing');
    }
    
    // Update individual steps
    Object.entries(progress.analysis_progress).forEach(([analysisType, stepProgress]) => {
        const stepElement = document.getElementById(`step-${analysisType}`);
        const progressBar = document.getElementById(`progress-${analysisType}`);
        const statusElement = stepElement?.querySelector('.step-status');
        const descriptionElement = stepElement?.querySelector('.step-description');
        
        if (stepElement && progressBar && statusElement) {
            // Update step class and status
            stepElement.className = `analysis-step ${stepProgress.status}`;
            statusElement.className = `step-status ${stepProgress.status}`;
            statusElement.textContent = stepProgress.status.charAt(0).toUpperCase() + stepProgress.status.slice(1);
            
            // Update progress bar
            const percent = stepProgress.progress_percent || 0;
            progressBar.style.width = `${percent}%`;
            
            if (stepProgress.status === 'processing') {
                progressBar.classList.add('processing');
            } else {
                progressBar.classList.remove('processing');
            }
            
            // Update description with current step
            if (stepProgress.current_step) {
                descriptionElement.textContent = stepProgress.current_step;
            }
        }
    });
}

// Update the runAnalysis method to use progress tracking
async runAnalysis() {
    console.log('Starting comprehensive analysis...');
    
    if (!this.currentProject) {
        alert('Please select a project first');
        return;
    }
    
    try {
        // Get available routes for the project
        const routesResponse = await fetch(`${this.apiBaseUrl}/projects/${this.currentProject}/routes`);
        const routesData = await routesResponse.json();
        
        if (!routesData.routes || routesData.routes.length === 0) {
            alert('No routes found for this project. Please upload KML files first.');
            return;
        }
        
        const selectedRoute = routesData.routes[0];
        
        // Update button and status
        const runBtn = document.getElementById('run-analysis-btn');
        const statusIndicator = document.querySelector('.status-indicator');
        
        runBtn.disabled = true;
        runBtn.textContent = 'Running Analysis...';
        statusIndicator.textContent = 'Processing...';
        statusIndicator.className = 'status-indicator status-processing';
        
        // Start progress tracking
        this.startProgressTracking(this.currentProject, selectedRoute.id);
        
        // Start comprehensive analysis
        const response = await fetch(`${this.apiBaseUrl}/projects/${this.currentProject}/routes/${selectedRoute.id}/run-comprehensive-analysis`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                kp_interval_meters: 10.0
            })
        });
        
        const result = await response.json();
        
        if (result.success) {
            // Show success message
            const message = `🎉 Comprehensive Pipeline Analysis Complete!\\n\\n` +
                `📊 Analysis Summary:\\n` +
                `• Project: ${result.project_name}\\n` +
                `• Route: ${result.route_name}\\n` +
                `• KP Points Generated: ${result.kp_points_created.toLocaleString()}\\n` +
                `• Sample Areas Created: ${result.sample_areas_created.toLocaleString()}\\n` +
                `• Vector Analysis Points: ${result.vector_analysis_points.toLocaleString()}\\n` +
                `• Total Area Analyzed: ${result.total_area_hectares.toFixed(2)} hectares\\n` +
                `• Average Azimuth: ${result.avg_azimuth_degrees ? result.avg_azimuth_degrees.toFixed(1) + '°' : 'N/A'}\\n` +
                `• Max Deflection Angle: ${result.max_deflection_degrees ? result.max_deflection_degrees.toFixed(1) + '°' : 'N/A'}\\n` +
                `• Processing Time: ${result.processing_time_seconds.toFixed(1)} seconds\\n\\n` +
                `✅ Analysis complete with real-time progress tracking!`;
            
            alert(message);
            
            // Update status
            statusIndicator.textContent = 'Analysis Complete';
            statusIndicator.className = 'status-indicator status-ready';
            
            // Reload routes
            this.reloadRoutes();
            
        } else {
            throw new Error(result.error || 'Analysis failed');
        }
        
    } catch (error) {
        console.error('Analysis error:', error);
        alert(`Analysis failed: ${error.message}`);
        
        const statusIndicator = document.querySelector('.status-indicator');
        statusIndicator.textContent = 'Error';
        statusIndicator.className = 'status-indicator status-error';
        
        this.closeProgressModal();
    } finally {
        // Re-enable button
        const runBtn = document.getElementById('run-analysis-btn');
        runBtn.disabled = false;
        runBtn.textContent = 'Run Analysis';
    }
}

// Add global function for modal close
window.closeProgressModal = () => {
    document.getElementById('progressModal').style.display = 'none';
};
'''

print("📋 JavaScript Code to Add/Replace in Pipeline_Analysis_R1.html:")
print("=" * 60)
print(js_code)
print("=" * 60)

print("\n✅ Progress Modal Framework Created!")
print("\nImplementation Steps:")
print("1. Add the API endpoint to pipeline_project_api.py")
print("2. Add the CSS styles to the <style> section")
print("3. Add the HTML modal to the page")
print("4. Replace the runAnalysis() method with the new version")
print("5. Test the real-time progress tracking!")
