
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

-- Classroom ownership

CREATE TABLE IF NOT EXISTS classrooms (
    classroom_id TEXT PRIMARY KEY,

    teacher_id TEXT NOT NULL
        REFERENCES teachers(teacher_id),

    display_name TEXT NOT NULL,

    grade_level INTEGER NOT NULL
        CHECK (grade_level BETWEEN 6 AND 8),

    created_at TEXT NOT NULL
        DEFAULT CURRENT_TIMESTAMP
);


-- Classroom membership

CREATE TABLE IF NOT EXISTS class_enrollments (
    classroom_id TEXT NOT NULL
        REFERENCES classrooms(classroom_id),

    student_id TEXT NOT NULL
        REFERENCES students(student_id),

    enrolled_at TEXT NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (classroom_id, student_id)
);


CREATE INDEX IF NOT EXISTS idx_classrooms_teacher
ON classrooms(teacher_id);


CREATE INDEX IF NOT EXISTS idx_enrollments_student
ON class_enrollments(student_id);


-- Deterministic classroom learning metrics

CREATE VIEW IF NOT EXISTS class_learning_profiles AS

SELECT
    e.classroom_id,
    p.skill,

    COUNT(*) AS enrolled_students,

    SUM(
        CASE
            WHEN p.total_observations > 0
            THEN 1 ELSE 0
        END
    ) AS students_observed,

    SUM(
        CASE
            WHEN p.total_observations = 0
            THEN 1 ELSE 0
        END
    ) AS students_unobserved,

    SUM(
        CASE
            WHEN p.practice_attempts > 0
            THEN 1 ELSE 0
        END
    ) AS students_with_practice,

    SUM(
        CASE
            WHEN p.independent_attempts > 0
            THEN 1 ELSE 0
        END
    ) AS students_with_independent_checks,

    SUM(p.total_observations)
        AS total_observations,

    SUM(p.practice_attempts)
        AS practice_attempts,

    SUM(p.practice_correct)
        AS practice_correct,

    SUM(p.independent_attempts)
        AS independent_attempts,

    SUM(p.independent_correct)
        AS independent_correct,

    SUM(p.hints_used)
        AS hints_used,

    MAX(p.last_observed_at)
        AS last_observed_at

FROM class_enrollments e

JOIN learning_profiles p
    ON p.student_id = e.student_id

GROUP BY e.classroom_id, p.skill;


-- Persistent curiosity graph

CREATE TABLE IF NOT EXISTS curiosity_nodes (

    node_id TEXT PRIMARY KEY,

    investigation_id TEXT NOT NULL
        REFERENCES investigations(investigation_id),

    parent_node_id TEXT,

    node_type TEXT NOT NULL
        CHECK (
            node_type IN (
                'question',
                'research_gap'
            )
        ),

    content TEXT NOT NULL
        CHECK (
            length(trim(content)) BETWEEN 1 AND 1000
        ),

    origin TEXT NOT NULL
        CHECK (
            origin IN (
                'ai_selected',
                'student_authored',
                'ai_suggested',
                'research_gap',
                'unknown'
            )
        ),

    status TEXT NOT NULL
        CHECK (
            status IN (
                'suggested',
                'selected',
                'explored',
                'unresolved',
                'dismissed'
            )
        ),

    metadata_json TEXT NOT NULL
        DEFAULT '{}',

    created_at TEXT NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    UNIQUE (
        investigation_id,
        node_id
    ),

    FOREIGN KEY (
        investigation_id,
        parent_node_id
    )
    REFERENCES curiosity_nodes (
        investigation_id,
        node_id
    ),

    CHECK (
        parent_node_id IS NULL
        OR parent_node_id <> node_id
    ),

    CHECK (
        parent_node_id IS NOT NULL
        OR node_type = 'question'
    ),

    CHECK (
        (
            node_type = 'research_gap'
            AND origin = 'research_gap'
            AND status IN (
                'unresolved',
                'explored',
                'dismissed'
            )
        )
        OR
        (
            node_type = 'question'
            AND origin <> 'research_gap'
        )
    )

);


-- Exactly one root question per investigation.

CREATE UNIQUE INDEX IF NOT EXISTS
    idx_curiosity_investigation_root
ON curiosity_nodes(investigation_id)
WHERE parent_node_id IS NULL;


-- Efficient graph traversal.

CREATE INDEX IF NOT EXISTS
    idx_curiosity_parent
ON curiosity_nodes(
    investigation_id,
    parent_node_id
);


-- Efficient investigation status queries.

CREATE INDEX IF NOT EXISTS
    idx_curiosity_status
ON curiosity_nodes(
    investigation_id,
    status
);


-- Classroom attribution for investigations.
-- New classroom investigations are automatically
-- visible to their assigned classroom teacher.

CREATE TABLE IF NOT EXISTS investigation_classrooms (

    investigation_id TEXT PRIMARY KEY
        REFERENCES investigations(investigation_id),

    classroom_id TEXT NOT NULL
        REFERENCES classrooms(classroom_id),

    student_id TEXT NOT NULL,

    created_at TEXT NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (
        classroom_id,
        student_id
    )
    REFERENCES class_enrollments (
        classroom_id,
        student_id
    )

);


CREATE INDEX IF NOT EXISTS
    idx_investigation_classrooms_classroom

ON investigation_classrooms(
    classroom_id,
    student_id
);


-- Ensure that the investigation owner matches
-- the student enrolled in the classroom.

CREATE TRIGGER IF NOT EXISTS
    validate_investigation_classroom_owner

BEFORE INSERT ON investigation_classrooms

FOR EACH ROW

WHEN NOT EXISTS (

    SELECT 1

    FROM investigations

    WHERE investigation_id = NEW.investigation_id

        AND student_id = NEW.student_id

)

BEGIN

    SELECT RAISE(
        ABORT,
        'Investigation student does not match enrollment'
    );

END;


-- Classroom attribution must remain immutable.

CREATE TRIGGER IF NOT EXISTS
    prevent_investigation_classroom_update

BEFORE UPDATE ON investigation_classrooms

FOR EACH ROW

BEGIN

    SELECT RAISE(
        ABORT,
        'Investigation classroom attribution is immutable'
    );

END;



