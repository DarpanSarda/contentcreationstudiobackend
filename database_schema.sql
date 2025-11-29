-- Content Creation Studio Backend - Database Schema
-- PostgreSQL Database Schema

-- =====================================================
-- WORKFLOWS TABLE
-- =====================================================

CREATE TABLE IF NOT EXISTS workflows (
    id SERIAL PRIMARY KEY,
    workflow_id VARCHAR(255) NOT NULL UNIQUE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    topic TEXT NOT NULL,
    stages JSONB NOT NULL DEFAULT '[]',
    current_stage VARCHAR(50),
    completed_stages JSONB DEFAULT '[]',
    failed_stages JSONB DEFAULT '[]',
    results JSONB DEFAULT '{}',
    errors JSONB DEFAULT '{}',
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    started_at TIMESTAMP,
    completed_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),

    -- Constraints
    CONSTRAINT valid_workflow_status CHECK (status IN ('pending', 'running', 'completed', 'failed', 'cancelled')),
    CONSTRAINT valid_current_stage CHECK (current_stage IN ('research', 'writing', 'image', 'publishing', NULL))
);

-- Indexes for workflows
CREATE INDEX idx_workflows_workflow_id ON workflows(workflow_id);
CREATE INDEX idx_workflows_user_id ON workflows(user_id);
CREATE INDEX idx_workflows_status ON workflows(status);
CREATE INDEX idx_workflows_current_stage ON workflows(current_stage);
CREATE INDEX idx_workflows_user_status ON workflows(user_id, status);
CREATE INDEX idx_workflows_user_current_stage ON workflows(user_id, current_stage);

-- Index for finding active workflows by stage
CREATE INDEX idx_workflows_active_by_stage ON workflows(user_id, current_stage, status)
WHERE status = 'running';

COMMENT ON TABLE workflows IS 'Stores orchestrated content creation workflow pipelines';
COMMENT ON COLUMN workflows.workflow_id IS 'Unique identifier for the workflow (UUID format)';
COMMENT ON COLUMN workflows.stages IS 'JSON array of stage names to execute (e.g., ["research", "writing", "image"])';
COMMENT ON COLUMN workflows.current_stage IS 'Currently executing stage (research, writing, image, publishing)';
COMMENT ON COLUMN workflows.completed_stages IS 'JSON array of successfully completed stages';
COMMENT ON COLUMN workflows.failed_stages IS 'JSON array of stages that failed';
COMMENT ON COLUMN workflows.results IS 'JSON object with results from each stage';
COMMENT ON COLUMN workflows.errors IS 'JSON object with error messages from failed stages';
COMMENT ON COLUMN workflows.status IS 'Workflow status: pending, running, completed, failed, cancelled';

-- =====================================================
-- SCHEDULED PUBLICATIONS TABLE
-- =====================================================

CREATE TABLE IF NOT EXISTS scheduled_publications (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    content_id INTEGER NOT NULL REFERENCES content(id) ON DELETE CASCADE,
    platforms JSONB NOT NULL DEFAULT '[]',
    scheduled_time TIMESTAMP NOT NULL,
    settings JSONB DEFAULT '{}',
    status VARCHAR(20) NOT NULL DEFAULT 'scheduled',
    published_at TIMESTAMP,
    error_message TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),

    -- Constraints
    CONSTRAINT valid_status CHECK (status IN ('scheduled', 'published', 'cancelled', 'failed')),
    CONSTRAINT future_schedule CHECK (scheduled_time > created_at)
);

-- Indexes for scheduled_publications
CREATE INDEX idx_scheduled_publications_user_id ON scheduled_publications(user_id);
CREATE INDEX idx_scheduled_publications_content_id ON scheduled_publications(content_id);
CREATE INDEX idx_scheduled_publications_status ON scheduled_publications(status);
CREATE INDEX idx_scheduled_publications_scheduled_time ON scheduled_publications(scheduled_time);
CREATE INDEX idx_scheduled_publications_user_status ON scheduled_publications(user_id, status);

-- Index for finding publications ready to publish
CREATE INDEX idx_scheduled_publications_pending ON scheduled_publications(scheduled_time, status)
WHERE status = 'scheduled';

COMMENT ON TABLE scheduled_publications IS 'Stores scheduled content publications for future publishing';
COMMENT ON COLUMN scheduled_publications.platforms IS 'JSON array of platform names to publish to';
COMMENT ON COLUMN scheduled_publications.settings IS 'JSON object with platform-specific settings';
COMMENT ON COLUMN scheduled_publications.status IS 'Publication status: scheduled, published, cancelled, failed';

-- =====================================================
-- PUBLISHING HISTORY TABLE
-- =====================================================

CREATE TABLE IF NOT EXISTS publishing_history (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    content_id INTEGER NOT NULL REFERENCES content(id) ON DELETE CASCADE,
    platform VARCHAR(50) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    url TEXT,
    published_at TIMESTAMP DEFAULT NOW(),
    error_message TEXT,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP DEFAULT NOW(),

    CONSTRAINT valid_publishing_status CHECK (status IN ('pending', 'success', 'failed'))
);

CREATE INDEX idx_publishing_history_user_id ON publishing_history(user_id);
CREATE INDEX idx_publishing_history_content_id ON publishing_history(content_id);
CREATE INDEX idx_publishing_history_platform ON publishing_history(platform);
CREATE INDEX idx_publishing_history_status ON publishing_history(status);
CREATE INDEX idx_publishing_history_user_platform ON publishing_history(user_id, platform);

COMMENT ON TABLE publishing_history IS 'Stores history of all content publications to platforms';
COMMENT ON COLUMN publishing_history.platform IS 'Platform name (wordpress, twitter, medium)';
COMMENT ON COLUMN publishing_history.status IS 'Publication status: pending, success, failed';

-- =====================================================
-- PUBLISHING CREDENTIALS TABLE
-- =====================================================

CREATE TABLE IF NOT EXISTS publishing_credentials (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    platform VARCHAR(50) NOT NULL,
    credentials JSONB NOT NULL,
    settings JSONB DEFAULT '{}',
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),

    CONSTRAINT unique_user_platform UNIQUE(user_id, platform)
);

CREATE INDEX idx_publishing_credentials_user_id ON publishing_credentials(user_id);
CREATE INDEX idx_publishing_credentials_platform ON publishing_credentials(platform);
CREATE INDEX idx_publishing_credentials_active ON publishing_credentials(user_id, is_active);

COMMENT ON TABLE publishing_credentials IS 'Stores encrypted platform credentials for users';
COMMENT ON COLUMN publishing_credentials.credentials IS 'JSON object with encrypted credentials';

-- =====================================================
-- SUPPORT TICKETS TABLE
-- =====================================================

CREATE TABLE IF NOT EXISTS support_tickets (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    subject VARCHAR(255) NOT NULL,
    description TEXT NOT NULL,
    priority VARCHAR(20) NOT NULL DEFAULT 'medium',
    category VARCHAR(50) NOT NULL DEFAULT 'general',
    status VARCHAR(20) NOT NULL DEFAULT 'open',
    response TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    resolved_at TIMESTAMP,

    CONSTRAINT valid_ticket_priority CHECK (priority IN ('low', 'medium', 'high', 'urgent')),
    CONSTRAINT valid_ticket_category CHECK (category IN ('general', 'platform_connection', 'technical_issue', 'feature_request', 'billing', 'other')),
    CONSTRAINT valid_ticket_status CHECK (status IN ('open', 'in_progress', 'resolved', 'closed'))
);

CREATE INDEX idx_support_tickets_user_id ON support_tickets(user_id);
CREATE INDEX idx_support_tickets_status ON support_tickets(status);
CREATE INDEX idx_support_tickets_priority ON support_tickets(priority);
CREATE INDEX idx_support_tickets_category ON support_tickets(category);

COMMENT ON TABLE support_tickets IS 'Stores user support tickets';
