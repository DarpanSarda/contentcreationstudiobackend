-- Database Migrations for Missing Tables
-- Run this to add missing tables required by routers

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

    -- Constraints
    CONSTRAINT valid_publishing_status CHECK (status IN ('pending', 'success', 'failed'))
);

-- Indexes for publishing_history
CREATE INDEX IF NOT EXISTS idx_publishing_history_user_id ON publishing_history(user_id);
CREATE INDEX IF NOT EXISTS idx_publishing_history_content_id ON publishing_history(content_id);
CREATE INDEX IF NOT EXISTS idx_publishing_history_platform ON publishing_history(platform);
CREATE INDEX IF NOT EXISTS idx_publishing_history_status ON publishing_history(status);
CREATE INDEX IF NOT EXISTS idx_publishing_history_user_platform ON publishing_history(user_id, platform);

COMMENT ON TABLE publishing_history IS 'Stores history of all content publications to platforms';
COMMENT ON COLUMN publishing_history.platform IS 'Platform name (wordpress, twitter, medium, etc.)';
COMMENT ON COLUMN publishing_history.status IS 'Publication status: pending, success, failed';
COMMENT ON COLUMN publishing_history.url IS 'Published content URL';
COMMENT ON COLUMN publishing_history.metadata IS 'Additional platform-specific metadata';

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

    -- Unique constraint: one credential per user per platform
    CONSTRAINT unique_user_platform UNIQUE(user_id, platform)
);

-- Indexes for publishing_credentials
CREATE INDEX IF NOT EXISTS idx_publishing_credentials_user_id ON publishing_credentials(user_id);
CREATE INDEX IF NOT EXISTS idx_publishing_credentials_platform ON publishing_credentials(platform);
CREATE INDEX IF NOT EXISTS idx_publishing_credentials_active ON publishing_credentials(user_id, is_active);

COMMENT ON TABLE publishing_credentials IS 'Stores encrypted platform credentials for users';
COMMENT ON COLUMN publishing_credentials.credentials IS 'JSON object with encrypted platform credentials';
COMMENT ON COLUMN publishing_credentials.settings IS 'Platform-specific settings';
COMMENT ON COLUMN publishing_credentials.is_active IS 'Whether credentials are active (soft delete)';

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

    -- Constraints
    CONSTRAINT valid_ticket_priority CHECK (priority IN ('low', 'medium', 'high', 'urgent')),
    CONSTRAINT valid_ticket_category CHECK (category IN ('general', 'platform_connection', 'technical_issue', 'feature_request', 'billing', 'other')),
    CONSTRAINT valid_ticket_status CHECK (status IN ('open', 'in_progress', 'resolved', 'closed'))
);

-- Indexes for support_tickets
CREATE INDEX IF NOT EXISTS idx_support_tickets_user_id ON support_tickets(user_id);
CREATE INDEX IF NOT EXISTS idx_support_tickets_status ON support_tickets(status);
CREATE INDEX IF NOT EXISTS idx_support_tickets_priority ON support_tickets(priority);
CREATE INDEX IF NOT EXISTS idx_support_tickets_category ON support_tickets(category);
CREATE INDEX IF NOT EXISTS idx_support_tickets_created_at ON support_tickets(created_at DESC);

COMMENT ON TABLE support_tickets IS 'Stores user support tickets';
COMMENT ON COLUMN support_tickets.priority IS 'Ticket priority: low, medium, high, urgent';
COMMENT ON COLUMN support_tickets.category IS 'Ticket category for classification';
COMMENT ON COLUMN support_tickets.status IS 'Ticket status: open, in_progress, resolved, closed';

-- =====================================================
-- ADD MISSING COLUMNS TO USERS TABLE
-- =====================================================

-- Add settings columns to users table if they don't exist
DO $$
BEGIN
    -- Theme column
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                   WHERE table_name='users' AND column_name='theme') THEN
        ALTER TABLE users ADD COLUMN theme VARCHAR(20) DEFAULT 'light';
    END IF;

    -- Language column
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                   WHERE table_name='users' AND column_name='language') THEN
        ALTER TABLE users ADD COLUMN language VARCHAR(10) DEFAULT 'en';
    END IF;

    -- Timezone column
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                   WHERE table_name='users' AND column_name='timezone') THEN
        ALTER TABLE users ADD COLUMN timezone VARCHAR(50) DEFAULT 'UTC';
    END IF;

    -- Email notifications column
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                   WHERE table_name='users' AND column_name='email_notifications') THEN
        ALTER TABLE users ADD COLUMN email_notifications BOOLEAN DEFAULT TRUE;
    END IF;

    -- Push notifications column
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                   WHERE table_name='users' AND column_name='push_notifications') THEN
        ALTER TABLE users ADD COLUMN push_notifications BOOLEAN DEFAULT TRUE;
    END IF;

    -- Preferences column (JSONB for additional settings)
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                   WHERE table_name='users' AND column_name='preferences') THEN
        ALTER TABLE users ADD COLUMN preferences JSONB DEFAULT '{}';
    END IF;
END $$;

COMMENT ON COLUMN users.theme IS 'User interface theme preference (light, dark)';
COMMENT ON COLUMN users.language IS 'User language preference (en, es, fr, etc.)';
COMMENT ON COLUMN users.timezone IS 'User timezone for scheduling (e.g., UTC, America/New_York)';
COMMENT ON COLUMN users.email_notifications IS 'Whether user wants email notifications';
COMMENT ON COLUMN users.push_notifications IS 'Whether user wants push notifications';
COMMENT ON COLUMN users.preferences IS 'Additional user preferences as JSON';

-- =====================================================
-- VERIFICATION QUERIES
-- =====================================================

-- Verify all tables exist
SELECT
    'publishing_history' as table_name,
    COUNT(*) as exists
FROM information_schema.tables
WHERE table_name = 'publishing_history'
UNION ALL
SELECT
    'publishing_credentials',
    COUNT(*)
FROM information_schema.tables
WHERE table_name = 'publishing_credentials'
UNION ALL
SELECT
    'support_tickets',
    COUNT(*)
FROM information_schema.tables
WHERE table_name = 'support_tickets';
