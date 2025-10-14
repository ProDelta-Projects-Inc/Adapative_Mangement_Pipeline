-- Add missing columns to existing pipeline_projects table
-- Run this script to update existing databases

DO $$ 
BEGIN
    -- Add project_status column if it doesn't exist
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name = 'pipeline_projects' 
        AND column_name = 'project_status'
    ) THEN
        ALTER TABLE pipeline_projects 
        ADD COLUMN project_status VARCHAR(50);
        
        -- Create index for the new column
        CREATE INDEX idx_pipeline_projects_project_status ON pipeline_projects(project_status);
        
        RAISE NOTICE 'Added project_status column and index to pipeline_projects table';
    ELSE
        RAISE NOTICE 'project_status column already exists in pipeline_projects table';
    END IF;
    
    -- Add proposed_row_width_m column if it doesn't exist
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name = 'pipeline_projects' 
        AND column_name = 'proposed_row_width_m'
    ) THEN
        ALTER TABLE pipeline_projects 
        ADD COLUMN proposed_row_width_m DECIMAL(5,2) DEFAULT 30.0;
        
        RAISE NOTICE 'Added proposed_row_width_m column to pipeline_projects table';
    ELSE
        RAISE NOTICE 'proposed_row_width_m column already exists in pipeline_projects table';
    END IF;
    
    -- Add flow_direction column if it doesn't exist
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name = 'pipeline_projects' 
        AND column_name = 'flow_direction'
    ) THEN
        ALTER TABLE pipeline_projects 
        ADD COLUMN flow_direction VARCHAR(20);
        
        RAISE NOTICE 'Added flow_direction column to pipeline_projects table';
    ELSE
        RAISE NOTICE 'flow_direction column already exists in pipeline_projects table';
    END IF;
END $$;
