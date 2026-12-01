
CREATE TABLE IF NOT EXISTS students (
    student_id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS teachers (
    teacher_id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS investigations (
    investigation_id TEXT PRIMARY KEY,
    student_id TEXT NOT NULL REFERENCES students(student_id),
    question TEXT NOT NULL,
    prediction TEXT NOT NULL,
    passage TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'started'
        CHECK (status IN (
            'started', 'completed', 'blocked', 'incomplete'
        )),
    state_json TEXT,
    question_shared INTEGER NOT NULL DEFAULT 0
        CHECK (question_shared IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at TEXT
);

CREATE TABLE IF NOT EXISTS mentor_drafts (
    draft_id TEXT PRIMARY KEY,
    investigation_id TEXT NOT NULL
        REFERENCES investigations(investigation_id),
    teacher_id TEXT NOT NULL REFERENCES teachers(teacher_id),
    revision INTEGER NOT NULL CHECK (revision >= 1),
    parent_draft_id TEXT REFERENCES mentor_drafts(draft_id),
    teacher_feedback TEXT,
    recommendation_json TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'draft'
        CHECK (status IN (
            'draft', 'approved', 'rejected', 'superseded'
        )),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (investigation_id, revision)
);

CREATE TABLE IF NOT EXISTS teacher_guidance (
    student_id TEXT NOT NULL REFERENCES students(student_id),
    version INTEGER NOT NULL CHECK (version >= 1),
    teacher_id TEXT NOT NULL REFERENCES teachers(teacher_id),
    draft_id TEXT NOT NULL UNIQUE REFERENCES mentor_drafts(draft_id),
    guidance TEXT NOT NULL,
    approved_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (student_id, version)
);

CREATE TABLE IF NOT EXISTS activities (
    investigation_id TEXT NOT NULL
        REFERENCES investigations(investigation_id),
    activity_id TEXT NOT NULL,
    activity_json TEXT NOT NULL,
    guidance_version INTEGER NOT NULL CHECK (guidance_version >= 0),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (investigation_id, activity_id)
);

CREATE TABLE IF NOT EXISTS observations (
    event_id TEXT PRIMARY KEY,
    investigation_id TEXT NOT NULL,
    activity_id TEXT NOT NULL,
    skill TEXT NOT NULL CHECK (skill IN (
        'vocabulary',
        'sentence_comprehension',
        'inferential_comprehension',
        'evidence_organization',
        'question_formulation'
    )),
    selected_option_id TEXT NOT NULL,
    result TEXT NOT NULL CHECK (result IN (
        'correct', 'incorrect', 'uncertain'
    )),
    practice_context TEXT NOT NULL CHECK (
        practice_context IN ('practice', 'independent')
    ),
    hint_used INTEGER NOT NULL CHECK (hint_used IN (0, 1)),
    first_attempt INTEGER NOT NULL CHECK (first_attempt IN (0, 1)),
    observation_json TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (investigation_id, activity_id)
        REFERENCES activities(investigation_id, activity_id)
);

CREATE INDEX IF NOT EXISTS idx_investigations_student
ON investigations(student_id);

CREATE INDEX IF NOT EXISTS idx_observations_investigation
ON observations(investigation_id);

CREATE VIEW IF NOT EXISTS learning_profiles AS

WITH skills(skill) AS (
    VALUES
        ('vocabulary'),
        ('sentence_comprehension'),
        ('inferential_comprehension'),
        ('evidence_organization'),
        ('question_formulation')
)

SELECT
    s.student_id,
    sk.skill,

    COUNT(o.event_id) AS total_observations,

    SUM(CASE
        WHEN o.practice_context = 'practice'
        THEN 1 ELSE 0
    END) AS practice_attempts,

    SUM(CASE
        WHEN o.practice_context = 'practice'
             AND o.result = 'correct'
        THEN 1 ELSE 0
    END) AS practice_correct,

    SUM(CASE
        WHEN o.practice_context = 'independent'
        THEN 1 ELSE 0
    END) AS independent_attempts,

    SUM(CASE
        WHEN o.practice_context = 'independent'
             AND o.result = 'correct'
        THEN 1 ELSE 0
    END) AS independent_correct,

    SUM(CASE
        WHEN o.hint_used = 1
        THEN 1 ELSE 0
    END) AS hints_used,

    MAX(o.created_at) AS last_observed_at

FROM students s

CROSS JOIN skills sk

LEFT JOIN investigations i
    ON i.student_id = s.student_id

LEFT JOIN observations o
    ON o.investigation_id = i.investigation_id
    AND o.skill = sk.skill

GROUP BY s.student_id, sk.skill;
