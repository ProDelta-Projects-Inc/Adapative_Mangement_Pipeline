-- Fix Database Schema - Add Missing Columns
-- Run this script to add the missing columns that are causing the HTTP 500 error

-- Connect to your database and run these commands:

-- Add missing columns to pipeline_projects table
ALTER TABLE pipeline_projects 
ADD COLUMN IF NOT EXISTS proposed_row_width_m DECIMAL(6,2) DEFAULT 30.0;

ALTER TABLE pipeline_projects 
ADD COLUMN IF NOT EXISTS flow_direction VARCHAR(20);

ALTER TABLE pipeline_projects 
ADD COLUMN IF NOT EXISTS pipeline_usage VARCHAR(50);

ALTER TABLE pipeline_projects 
ADD COLUMN IF NOT EXISTS is_custom_diameter BOOLEAN DEFAULT FALSE;

ALTER TABLE pipeline_projects 
ADD COLUMN IF NOT EXISTS multiline_pipelines JSONB DEFAULT '[]'::jsonb;

-- Add indexes for better performance
CREATE INDEX IF NOT EXISTS idx_pipeline_projects_flow_direction ON pipeline_projects(flow_direction);
CREATE INDEX IF NOT EXISTS idx_pipeline_projects_usage ON pipeline_projects(pipeline_usage);
CREATE INDEX IF NOT EXISTS idx_pipeline_projects_row_width ON pipeline_projects(proposed_row_width_m);

-- Verify the columns were added
SELECT column_name, data_type, is_nullable, column_default 
FROM information_schema.columns 
WHERE table_name = 'pipeline_projects' 
ORDER BY ordinal_position;

COMMENT ON COLUMN pipeline_projects.proposed_row_width_m IS 'Proposed Right-of-Way width in meters';
COMMENT ON COLUMN pipeline_projects.flow_direction IS 'Direction that KP values increase (north, south, east, west, etc.)';
COMMENT ON COLUMN pipeline_projects.pipeline_usage IS 'What commodity the pipeline transports (oil, gas, water, etc.)';
COMMENT ON COLUMN pipeline_projects.is_custom_diameter IS 'Whether a custom diameter was specified';
COMMENT ON COLUMN pipeline_projects.multiline_pipelines IS 'JSON array of pipeline specifications for multi-line corridors';
