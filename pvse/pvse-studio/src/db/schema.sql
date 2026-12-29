-- PVSE Studio Database Schema
-- SQLite with sqlite-vec extension for vector embeddings

-- ============================================================================
-- CORE TABLES
-- ============================================================================

-- Users (local only)
CREATE TABLE users (
    user_id TEXT PRIMARY KEY,
    username TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    preferences_json TEXT NOT NULL DEFAULT '{}'
);

-- Projects
CREATE TABLE projects (
    project_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(user_id),
    title TEXT NOT NULL,
    goal TEXT NOT NULL,
    target_audience TEXT,
    max_duration_seconds INTEGER,
    status TEXT NOT NULL DEFAULT 'active',
    config_json TEXT NOT NULL DEFAULT '{}',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP
);

-- Episodes (for series)
CREATE TABLE episodes (
    episode_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(project_id),
    episode_number INTEGER NOT NULL,
    title TEXT,
    status TEXT NOT NULL DEFAULT 'planning',
    narrative_json TEXT NOT NULL DEFAULT '{}',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Productions (each production run)
CREATE TABLE productions (
    production_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(project_id),
    episode_id TEXT REFERENCES episodes(episode_id),
    status TEXT NOT NULL DEFAULT 'initializing',
    current_stage TEXT NOT NULL,
    narrative_json TEXT NOT NULL,
    budgets_json TEXT NOT NULL,
    preference_model_version INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP
);

-- ============================================================================
-- AGENT OUTPUTS
-- ============================================================================

-- Screenplays
CREATE TABLE screenplays (
    screenplay_id TEXT PRIMARY KEY,
    production_id TEXT NOT NULL REFERENCES productions(production_id),
    content_json TEXT NOT NULL,
    version INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Director Plans
CREATE TABLE director_plans (
    plan_id TEXT PRIMARY KEY,
    production_id TEXT NOT NULL REFERENCES productions(production_id),
    content_json TEXT NOT NULL,
    version INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Character Packages
CREATE TABLE character_packages (
    package_id TEXT PRIMARY KEY,
    production_id TEXT NOT NULL REFERENCES productions(production_id),
    character_id TEXT NOT NULL,
    content_json TEXT NOT NULL,
    version INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Environment Packages
CREATE TABLE environment_packages (
    package_id TEXT PRIMARY KEY,
    production_id TEXT NOT NULL REFERENCES productions(production_id),
    setting_id TEXT NOT NULL,
    content_json TEXT NOT NULL,
    version INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Animation Plans
CREATE TABLE animation_plans (
    plan_id TEXT PRIMARY KEY,
    production_id TEXT NOT NULL REFERENCES productions(production_id),
    shot_id TEXT NOT NULL,
    content_json TEXT NOT NULL,
    version INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Animatics
CREATE TABLE animatics (
    animatic_id TEXT PRIMARY KEY,
    production_id TEXT NOT NULL REFERENCES productions(production_id),
    content_json TEXT NOT NULL,
    version INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Audio Sessions
CREATE TABLE audio_sessions (
    session_id TEXT PRIMARY KEY,
    production_id TEXT NOT NULL REFERENCES productions(production_id),
    mode TEXT NOT NULL,
    content_json TEXT NOT NULL,
    alignment_json TEXT,
    quality_json TEXT,
    version INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Processed Audio
CREATE TABLE processed_audio (
    audio_id TEXT PRIMARY KEY,
    production_id TEXT NOT NULL REFERENCES productions(production_id),
    stems_json TEXT NOT NULL,
    version INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Cuts (Rough/Fine)
CREATE TABLE cuts (
    cut_id TEXT PRIMARY KEY,
    production_id TEXT NOT NULL REFERENCES productions(production_id),
    type TEXT NOT NULL CHECK (type IN ('rough', 'fine')),
    content_json TEXT NOT NULL,
    version INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Final Outputs
CREATE TABLE final_outputs (
    output_id TEXT PRIMARY KEY,
    production_id TEXT NOT NULL REFERENCES productions(production_id),
    video_path TEXT NOT NULL,
    audio_stems_json TEXT NOT NULL,
    qc_report_json TEXT,
    deliverables_json TEXT,
    version INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- GATE SYSTEM
-- ============================================================================

CREATE TABLE gate_reviews (
    review_id TEXT PRIMARY KEY,
    production_id TEXT NOT NULL REFERENCES productions(production_id),
    gate_number INTEGER NOT NULL CHECK (gate_number IN (1, 2, 3)),
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'changes_requested', 'rejected')),
    sections_json TEXT NOT NULL,
    feedback_json TEXT,
    decision TEXT CHECK (decision IN ('approve', 'request_changes', 'reject')),
    modifications_json TEXT,
    decided_at TIMESTAMP,
    decided_by TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- LEARNING & FEEDBACK
-- ============================================================================

-- Feedback Events (append-only log)
CREATE TABLE feedback_events (
    event_id TEXT PRIMARY KEY,
    timestamp INTEGER NOT NULL,
    user_id TEXT NOT NULL,
    project_id TEXT NOT NULL REFERENCES projects(project_id),
    episode_id TEXT REFERENCES episodes(episode_id),
    production_id TEXT REFERENCES productions(production_id),
    agent TEXT NOT NULL,
    stage TEXT NOT NULL,
    element_type TEXT NOT NULL,
    element_id TEXT NOT NULL,
    context_embedding BLOB NOT NULL, -- 384-dim vector (sqlite-vec)
    action TEXT NOT NULL CHECK (action IN ('approve', 'reject', 'modify', 'skip')),
    modification_json TEXT,
    rating INTEGER CHECK (rating BETWEEN 1 AND 5),
    time_spent_ms INTEGER NOT NULL,
    redo_count INTEGER DEFAULT 0,
    zoom_level REAL,
    viewport_width INTEGER,
    viewport_height INTEGER,
    final_version_hash TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Preference Models (versioned)
CREATE TABLE preference_models (
    model_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    version INTEGER NOT NULL,
    global_json TEXT NOT NULL,
    by_agent_json TEXT NOT NULL,
    by_element_type_json TEXT NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- CONTINUITY REGISTRIES
-- ============================================================================

CREATE TABLE character_registry (
    character_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(project_id),
    name TEXT NOT NULL,
    package_json TEXT NOT NULL,
    first_appearance_episode_id TEXT REFERENCES episodes(episode_id),
    last_appearance_episode_id TEXT REFERENCES episodes(episode_id),
    appearance_count INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE environment_registry (
    setting_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(project_id),
    name TEXT NOT NULL,
    package_json TEXT NOT NULL,
    first_appearance_episode_id TEXT REFERENCES episodes(episode_id),
    last_appearance_episode_id TEXT REFERENCES episodes(episode_id),
    appearance_count INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- BUDGET TRACKING
-- ============================================================================

CREATE TABLE budget_allocations (
    allocation_id TEXT PRIMARY KEY,
    production_id TEXT NOT NULL REFERENCES productions(production_id),
    stage TEXT NOT NULL,
    compute_json TEXT NOT NULL,
    render_quality_json TEXT NOT NULL,
    asset_complexity_json TEXT NOT NULL,
    time_json TEXT NOT NULL,
    actual_usage_json TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- VECTOR INDEX (sqlite-vec)
-- ============================================================================

-- Feedback embeddings for similarity search
CREATE VIRTUAL TABLE feedback_embeddings USING vec0(
    event_id TEXT PRIMARY KEY,
    embedding FLOAT[384]
);

-- Element embeddings for pattern clustering
CREATE VIRTUAL TABLE element_embeddings USING vec0(
    element_id TEXT PRIMARY KEY,
    element_type TEXT NOT NULL,
    embedding FLOAT[384]
);

-- ============================================================================
-- INDEXES
-- ============================================================================

CREATE INDEX idx_projects_user ON projects(user_id);
CREATE INDEX idx_projects_status ON projects(status);
CREATE INDEX idx_episodes_project ON episodes(project_id);
CREATE INDEX idx_productions_project ON productions(project_id);
CREATE INDEX idx_productions_episode ON productions(episode_id);
CREATE INDEX idx_productions_status ON productions(status);
CREATE INDEX idx_feedback_user ON feedback_events(user_id);
CREATE INDEX idx_feedback_production ON feedback_events(production_id);
CREATE INDEX idx_feedback_element ON feedback_events(element_type, element_id);
CREATE INDEX idx_feedback_timestamp ON feedback_events(timestamp);
CREATE INDEX idx_gate_reviews_production ON gate_reviews(production_id);
CREATE INDEX idx_character_registry_project ON character_registry(project_id);
CREATE INDEX idx_environment_registry_project ON environment_registry(project_id);
CREATE INDEX idx_budget_allocations_production ON budget_allocations(production_id);

-- ============================================================================
-- TRIGGERS
-- ============================================================================

CREATE TRIGGER update_projects_timestamp 
AFTER UPDATE ON projects
BEGIN
    UPDATE projects SET updated_at = CURRENT_TIMESTAMP WHERE project_id = NEW.project_id;
END;

CREATE TRIGGER update_episodes_timestamp 
AFTER UPDATE ON episodes
BEGIN
    UPDATE episodes SET updated_at = CURRENT_TIMESTAMP WHERE episode_id = NEW.episode_id;
END;

CREATE TRIGGER update_productions_timestamp 
AFTER UPDATE ON productions
BEGIN
    UPDATE productions SET updated_at = CURRENT_TIMESTAMP WHERE production_id = NEW.production_id;
END;

CREATE TRIGGER update_character_registry_timestamp 
AFTER UPDATE ON character_registry
BEGIN
    UPDATE character_registry SET updated_at = CURRENT_TIMESTAMP WHERE character_id = NEW.character_id;
END;

CREATE TRIGGER update_environment_registry_timestamp 
AFTER UPDATE ON environment_registry
BEGIN
    UPDATE environment_registry SET updated_at = CURRENT_TIMESTAMP WHERE setting_id = NEW.setting_id;
END;

-- Sync vec tables on feedback insert
CREATE TRIGGER sync_feedback_embeddings
AFTER INSERT ON feedback_events
WHEN NEW.context_embedding IS NOT NULL
BEGIN
    INSERT INTO feedback_embeddings(event_id, embedding) 
    VALUES (NEW.event_id, NEW.context_embedding);
END;

CREATE TRIGGER sync_element_embeddings
AFTER INSERT ON character_packages
WHEN NEW.content_json IS NOT NULL
BEGIN
    -- Element embedding would be generated by application layer
    -- This is a placeholder for the trigger structure
END;