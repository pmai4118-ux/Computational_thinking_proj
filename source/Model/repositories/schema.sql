-- Versioned SQLite schema for interview practice content, sessions, answers, and evaluations (F04)

CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY CHECK (version >= 1),
    applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS skills (
    id TEXT PRIMARY KEY,
    label TEXT NOT NULL,
    description TEXT
);

CREATE TABLE IF NOT EXISTS sources (
    id TEXT PRIMARY KEY,
    url TEXT,
    revision TEXT,
    author TEXT,
    license_identifier TEXT,
    license_url TEXT,
    license_status TEXT NOT NULL,
    collected_at TEXT,
    required_notice TEXT
);

CREATE TABLE IF NOT EXISTS rubrics (
    id TEXT NOT NULL,
    version INTEGER NOT NULL CHECK (version >= 1),
    criteria_json TEXT NOT NULL,
    review_json TEXT NOT NULL,
    PRIMARY KEY (id, version)
);

CREATE TABLE IF NOT EXISTS questions (
    id TEXT NOT NULL,
    version INTEGER NOT NULL CHECK (version >= 1),
    category TEXT NOT NULL,
    language TEXT NOT NULL,
    role TEXT NOT NULL,
    level TEXT NOT NULL,
    difficulty TEXT NOT NULL,
    prompt TEXT NOT NULL,
    skill_ids_json TEXT NOT NULL,
    rubric_id TEXT NOT NULL,
    rubric_version INTEGER NOT NULL CHECK (rubric_version >= 1),
    source_id TEXT NOT NULL,
    review_status TEXT NOT NULL,
    review_json TEXT NOT NULL,
    original_content TEXT,
    adaptation_note TEXT,
    code TEXT,
    code_language TEXT,
    constraints_json TEXT NOT NULL,
    coding_config_json TEXT,
    replay_grounding_json TEXT,
    is_active INTEGER NOT NULL DEFAULT 1,
    PRIMARY KEY (id, version),
    FOREIGN KEY (rubric_id, rubric_version) REFERENCES rubrics (id, version),
    FOREIGN KEY (source_id) REFERENCES sources (id)
);

CREATE TABLE IF NOT EXISTS exercises (
    id TEXT NOT NULL,
    version INTEGER NOT NULL CHECK (version >= 1),
    title TEXT NOT NULL,
    summary TEXT NOT NULL,
    instructions TEXT NOT NULL,
    related_skill_ids_json TEXT NOT NULL,
    prerequisite_ids_json TEXT NOT NULL,
    target_criterion_types_json TEXT NOT NULL,
    estimated_duration_minutes INTEGER,
    observable_outcome TEXT,
    source_id TEXT NOT NULL,
    review_status TEXT NOT NULL,
    review_json TEXT NOT NULL,
    PRIMARY KEY (id, version),
    FOREIGN KEY (source_id) REFERENCES sources (id)
);

CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    owner_token_hash TEXT NOT NULL,
    role TEXT NOT NULL,
    level TEXT NOT NULL,
    language TEXT NOT NULL,
    state TEXT NOT NULL,
    question_refs_json TEXT NOT NULL,
    current_index INTEGER NOT NULL CHECK (current_index >= 0),
    answer_refs_json TEXT NOT NULL,
    created_at TEXT,
    updated_at TEXT,
    evaluation_timing TEXT NOT NULL DEFAULT 'per_question',
    session_kind TEXT NOT NULL DEFAULT 'standard',
    track TEXT NOT NULL DEFAULT 'python_backend',
    blueprint_id TEXT,
    jd_analysis_id TEXT,
    selection_notice TEXT,
    elapsed_seconds INTEGER NOT NULL DEFAULT 0 CHECK (elapsed_seconds >= 0)
);

CREATE INDEX IF NOT EXISTS idx_sessions_owner ON sessions (owner_token_hash);

CREATE TABLE IF NOT EXISTS answers (
    id TEXT NOT NULL,
    revision INTEGER NOT NULL CHECK (revision >= 1),
    session_id TEXT NOT NULL,
    question_id TEXT NOT NULL,
    question_version INTEGER NOT NULL CHECK (question_version >= 1),
    rubric_id TEXT NOT NULL,
    rubric_version INTEGER NOT NULL CHECK (rubric_version >= 1),
    text TEXT NOT NULL,
    submitted_at TEXT NOT NULL,
    client_submission_id TEXT,
    PRIMARY KEY (id, revision),
    UNIQUE (session_id, client_submission_id),
    FOREIGN KEY (session_id) REFERENCES sessions (id),
    FOREIGN KEY (question_id, question_version) REFERENCES questions (id, version),
    FOREIGN KEY (rubric_id, rubric_version) REFERENCES rubrics (id, version)
);

CREATE INDEX IF NOT EXISTS idx_answers_session ON answers (session_id);

CREATE TABLE IF NOT EXISTS answer_drafts (
    session_id TEXT NOT NULL,
    question_id TEXT NOT NULL,
    question_version INTEGER NOT NULL CHECK (question_version >= 1),
    text TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    keep_in_history INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (session_id, question_id, question_version),
    FOREIGN KEY (session_id) REFERENCES sessions (id),
    FOREIGN KEY (question_id, question_version) REFERENCES questions (id, version)
);

CREATE TABLE IF NOT EXISTS evaluations (
    id TEXT NOT NULL,
    version INTEGER NOT NULL CHECK (version >= 1),
    status TEXT NOT NULL,
    answer_id TEXT NOT NULL,
    answer_revision INTEGER NOT NULL CHECK (answer_revision >= 1),
    question_id TEXT NOT NULL,
    question_version INTEGER NOT NULL CHECK (question_version >= 1),
    rubric_id TEXT NOT NULL,
    rubric_version INTEGER NOT NULL CHECK (rubric_version >= 1),
    total_score INTEGER,
    maximum_score INTEGER,
    failure_code TEXT,
    failure_message TEXT,
    evaluated_at TEXT,
    prompt_version TEXT,
    model_id TEXT,
    demo_mode_label TEXT,
    PRIMARY KEY (id, version),
    FOREIGN KEY (answer_id, answer_revision) REFERENCES answers (id, revision),
    FOREIGN KEY (question_id, question_version) REFERENCES questions (id, version),
    FOREIGN KEY (rubric_id, rubric_version) REFERENCES rubrics (id, version)
);

CREATE INDEX IF NOT EXISTS idx_evaluations_answer ON evaluations (answer_id, answer_revision);

CREATE TABLE IF NOT EXISTS evaluation_criterion_checks (
    evaluation_id TEXT NOT NULL,
    evaluation_version INTEGER NOT NULL,
    position INTEGER NOT NULL CHECK (position >= 0),
    criterion_id TEXT NOT NULL,
    status TEXT NOT NULL,
    score INTEGER,
    evidence_json TEXT NOT NULL,
    explanation TEXT NOT NULL,
    unresolved_reason TEXT,
    PRIMARY KEY (evaluation_id, evaluation_version, criterion_id),
    FOREIGN KEY (evaluation_id, evaluation_version) REFERENCES evaluations (id, version) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS competency_profiles (
    owner_token_hash TEXT NOT NULL,
    skill_id TEXT NOT NULL,
    criterion_type TEXT NOT NULL,
    observed_count INTEGER NOT NULL CHECK (observed_count >= 1),
    met_count INTEGER NOT NULL CHECK (met_count >= 0),
    unmet_count INTEGER NOT NULL CHECK (unmet_count >= 0),
    unresolved_count INTEGER NOT NULL CHECK (unresolved_count >= 0),
    latest_status TEXT NOT NULL,
    latest_evaluated_at TEXT NOT NULL,
    latest_session_id TEXT NOT NULL,
    latest_answer_id TEXT NOT NULL,
    latest_answer_revision INTEGER NOT NULL CHECK (latest_answer_revision >= 1),
    latest_evaluation_id TEXT NOT NULL,
    latest_evaluation_version INTEGER NOT NULL CHECK (latest_evaluation_version >= 1),
    latest_criterion_id TEXT NOT NULL,
    recent_scored_json TEXT NOT NULL,
    PRIMARY KEY (owner_token_hash, skill_id, criterion_type),
    FOREIGN KEY (skill_id) REFERENCES skills (id),
    FOREIGN KEY (latest_session_id) REFERENCES sessions (id)
);

CREATE TABLE IF NOT EXISTS job_analyses (
    id TEXT PRIMARY KEY,
    owner_token_hash TEXT NOT NULL,
    title TEXT,
    company TEXT,
    raw_text TEXT NOT NULL,
    source_url TEXT,
    published_at TEXT,
    collected_at TEXT NOT NULL,
    normalization_version TEXT NOT NULL,
    matched_skills_json TEXT NOT NULL,
    unmatched_terms_json TEXT NOT NULL,
    detected_meta_json TEXT,
    topics_json TEXT NOT NULL DEFAULT '[]',
    ai_prep_json TEXT,
    ai_prep_status TEXT NOT NULL DEFAULT 'pending',
    ai_failure_code TEXT,
    ai_failure_message TEXT
);

CREATE INDEX IF NOT EXISTS idx_job_analyses_owner ON job_analyses (owner_token_hash);

CREATE TABLE IF NOT EXISTS follow_up_probes (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    owner_token_hash TEXT NOT NULL,
    answer_id TEXT NOT NULL,
    answer_revision INTEGER NOT NULL CHECK (answer_revision >= 1),
    question_id TEXT NOT NULL,
    question_version INTEGER NOT NULL CHECK (question_version >= 1),
    rubric_id TEXT NOT NULL,
    rubric_version INTEGER NOT NULL CHECK (rubric_version >= 1),
    criterion_id TEXT NOT NULL,
    criterion_label TEXT NOT NULL,
    trigger_kind TEXT NOT NULL,
    probe_prompt TEXT NOT NULL,
    choice_reason TEXT NOT NULL,
    status TEXT NOT NULL,
    response_text TEXT,
    outcome_status TEXT,
    outcome_score INTEGER,
    outcome_max_score INTEGER,
    outcome_explanation TEXT,
    outcome_quote TEXT,
    created_at TEXT NOT NULL,
    answered_at TEXT,
    FOREIGN KEY (session_id) REFERENCES sessions (id),
    FOREIGN KEY (answer_id, answer_revision) REFERENCES answers (id, revision)
);

CREATE INDEX IF NOT EXISTS idx_follow_up_probes_session ON follow_up_probes (session_id);
CREATE INDEX IF NOT EXISTS idx_follow_up_probes_answer ON follow_up_probes (answer_id, answer_revision);

CREATE TABLE IF NOT EXISTS decision_replay_runs (
    id TEXT PRIMARY KEY,
    scenario_id TEXT NOT NULL,
    scenario_version INTEGER NOT NULL CHECK (scenario_version >= 1),
    owner_token_hash TEXT NOT NULL,
    current_checkpoint_id TEXT,
    completed INTEGER NOT NULL CHECK (completed IN (0, 1)),
    steps_json TEXT NOT NULL,
    tree_json TEXT,
    linked_session_id TEXT,
    linked_answer_id TEXT,
    linked_answer_revision INTEGER,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_decision_replay_runs_owner ON decision_replay_runs (owner_token_hash);

CREATE TABLE IF NOT EXISTS learning_plans (
    id TEXT PRIMARY KEY,
    owner_token_hash TEXT NOT NULL,
    language TEXT NOT NULL,
    catalog_version TEXT NOT NULL,
    jd_analysis_id TEXT,
    request_json TEXT NOT NULL,
    plan_json TEXT NOT NULL,
    is_active INTEGER NOT NULL CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_learning_plans_owner_active
    ON learning_plans (owner_token_hash, language, is_active);

CREATE TABLE IF NOT EXISTS learning_progress (
    owner_token_hash TEXT NOT NULL,
    language TEXT NOT NULL,
    catalog_version TEXT NOT NULL,
    item_key TEXT NOT NULL,
    completed_at TEXT NOT NULL,
    PRIMARY KEY (owner_token_hash, language, catalog_version, item_key)
);

CREATE TABLE IF NOT EXISTS practice_attempt_links (
    attempt_session_id TEXT PRIMARY KEY REFERENCES sessions(id) ON DELETE CASCADE,
    source_session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    source_answer_id TEXT NOT NULL,
    source_revision INTEGER NOT NULL CHECK(source_revision > 0),
    source_evaluation_id TEXT NOT NULL,
    source_evaluation_version INTEGER NOT NULL CHECK(source_evaluation_version > 0),
    criterion_id TEXT NOT NULL,
    exercise_id TEXT,
    exercise_version INTEGER,
    mode TEXT NOT NULL CHECK(mode IN ('same_version','updated_independent')),
    target_rubric_id TEXT NOT NULL,
    target_rubric_version INTEGER NOT NULL,
    request_id TEXT NOT NULL CHECK(length(request_id) BETWEEN 1 AND 128),
    created_at TEXT NOT NULL,
    UNIQUE(source_session_id, request_id),
    CHECK(source_session_id <> attempt_session_id),
    CHECK((exercise_id IS NULL) = (exercise_version IS NULL)),
    FOREIGN KEY(source_answer_id,source_revision) REFERENCES answers(id,revision) ON DELETE CASCADE,
    FOREIGN KEY(source_evaluation_id,source_evaluation_version) REFERENCES evaluations(id,version) ON DELETE CASCADE,
    FOREIGN KEY(target_rubric_id,target_rubric_version) REFERENCES rubrics(id,version)
);
CREATE INDEX IF NOT EXISTS idx_attempt_source ON practice_attempt_links
    (source_session_id,source_answer_id,source_revision,criterion_id);
CREATE TABLE IF NOT EXISTS practice_requests (
    source_session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    request_id TEXT NOT NULL CHECK(length(request_id) BETWEEN 1 AND 128),
    attempt_session_id TEXT NOT NULL REFERENCES practice_attempt_links(attempt_session_id) ON DELETE CASCADE,
    signature TEXT NOT NULL,
    PRIMARY KEY(source_session_id,request_id)
);

-- A row exists only after both completion events. Never overwrite a pinned result.
CREATE TABLE IF NOT EXISTS practice_results (
    attempt_session_id TEXT PRIMARY KEY REFERENCES practice_attempt_links(attempt_session_id) ON DELETE CASCADE,
    answer_id TEXT NOT NULL,
    revision INTEGER NOT NULL,
    evaluation_id TEXT NOT NULL,
    evaluation_version INTEGER NOT NULL,
    FOREIGN KEY(answer_id, revision) REFERENCES answers(id,revision) ON DELETE RESTRICT,
    FOREIGN KEY(evaluation_id, evaluation_version) REFERENCES evaluations(id,version) ON DELETE RESTRICT
);
