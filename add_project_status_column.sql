-- Add missing project_status column
-- This is the minimal fix needed for the HTTP 500 error

ALTER TABLE pipeline_projects 
ADD COLUMN IF NOT EXISTS project_status VARCHAR(50);

-- Add index for performance
CREATE INDEX IF NOT EXISTS idx_pipeline_projects_project_status ON pipeline_projects(project_status);

-- Verify the column was added
SELECT column_name, data_type, is_nullable 
FROM information_schema.columns 
WHERE table_name = 'pipeline_projects' 
AND column_name = 'project_status';
