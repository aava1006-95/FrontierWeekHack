
import json

from hashlib import sha256

from api.schemas.curiosity import QuestionOption
from api.schemas.research import EvidencePack

from api.storage.database import (
    database_connection,
    initialize_database,
    get_database_path,
)



from api.storage.learning_store import serialize

from api.storage.discovery_graph import (
    build_discovery_nodes,
)


def stable_node_id(*parts):

    digest = sha256(
        serialize(list(parts)).encode("utf-8")
    ).hexdigest()

    return f"curiosity_{digest}"


def clean_content(content):

    if not isinstance(content, str):
        raise ValueError("Content must be text")

    content = content.strip()

    if not 1 <= len(content) <= 1000:

        raise ValueError(
            "Content must contain 1 to 1000 characters"
        )

    return content


class CuriosityStore:

    def __init__(self, db_path=None):

        self.db_path = (
            db_path
            if db_path is not None
            else get_database_path()
        )

        initialize_database(self.db_path)

    def _require_investigation(
        self,
        db,
        investigation_id,
        student_id,
    ):

        investigation = db.execute(
            """
            SELECT *
            FROM investigations
            WHERE investigation_id = ?
                AND student_id = ?
            """,
            (
                investigation_id,
                student_id,
            ),
        ).fetchone()

        if investigation is None:

            raise PermissionError(
                "Investigation unavailable to this student"
            )

        return investigation

    def _require_node(
        self,
        db,
        investigation_id,
        node_id,
    ):

        node = db.execute(
            """
            SELECT *
            FROM curiosity_nodes
            WHERE investigation_id = ?
                AND node_id = ?
            """,
            (
                investigation_id,
                node_id,
            ),
        ).fetchone()

        if node is None:

            raise ValueError(
                "Unknown curiosity node"
            )

        return node

    def _require_root(
        self,
        db,
        investigation_id,
    ):

        root = db.execute(
            """
            SELECT *
            FROM curiosity_nodes
            WHERE investigation_id = ?
                AND parent_node_id IS NULL
            """,
            (investigation_id,),
        ).fetchone()

        if root is None:

            raise ValueError(
                "Investigation has no curiosity root"
            )

        return root

    def _insert_node(
        self,
        db,
        *,
        node_id,
        investigation_id,
        parent_node_id,
        node_type,
        content,
        origin,
        status,
        metadata,
    ):

        content = clean_content(content)

        metadata_json = serialize(metadata)

        existing = db.execute(
            """
            SELECT *
            FROM curiosity_nodes
            WHERE node_id = ?
            """,
            (node_id,),
        ).fetchone()

        if existing is not None:

            expected = (
                investigation_id,
                parent_node_id,
                node_type,
                content,
                origin,
                metadata_json,
            )

            actual = (
                existing["investigation_id"],
                existing["parent_node_id"],
                existing["node_type"],
                existing["content"],
                existing["origin"],
                existing["metadata_json"],
            )

            if actual != expected:

                raise ValueError(
                    "Curiosity node conflicts with "
                    "existing content"
                )

            # Preserve later status transitions.
            return node_id

        db.execute(
            """
            INSERT INTO curiosity_nodes (
                node_id,
                investigation_id,
                parent_node_id,
                node_type,
                content,
                origin,
                status,
                metadata_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                node_id,
                investigation_id,
                parent_node_id,
                node_type,
                content,
                origin,
                status,
                metadata_json,
            ),
        )

        return node_id

    def register_root_question(
        self,
        *,
        investigation_id,
        student_id,
        question: QuestionOption,
    ):
        """
        Register the AI-generated question
        explicitly selected by the student.
        """

        question = QuestionOption.model_validate(
            question
        )

        node_id = stable_node_id(
            investigation_id,
            "root",
        )

        with database_connection(self.db_path) as db:

            db.execute("BEGIN IMMEDIATE")

            investigation = self._require_investigation(
                db,
                investigation_id,
                student_id,
            )

            if investigation["question"] != question.question:

                raise ValueError(
                    "Question does not match investigation"
                )

            prediction = investigation["prediction"]

            if prediction not in [
                *question.prediction_options,
                "I'm not sure yet",
            ]:

                raise ValueError(
                    "Prediction does not match "
                    "available choices"
                )

            metadata = {
                "question_id": question.id,
                "question_type": question.type,
                "passage_id": question.passage_id,
                "objective_id": question.objective_id,
                "search_topics": question.search_topics,
                "prediction": prediction,
                "prediction_origin": "ai_selected",
            }

            return self._insert_node(
                db,
                node_id=node_id,
                investigation_id=investigation_id,
                parent_node_id=None,
                node_type="question",
                content=question.question,
                origin="ai_selected",
                status="selected",
                metadata=metadata,
            )

    def record_research_outcome(
        self,
        *,
        investigation_id,
        student_id,
        evidence: EvidencePack,
    ):
        """
        Project a persisted research outcome
        into the curiosity graph.

        Research gaps are not student interests
        until a student chooses to explore them.
        """

        evidence = EvidencePack.model_validate(
            evidence
        )

        with database_connection(self.db_path) as db:

            db.execute("BEGIN IMMEDIATE")

            investigation = self._require_investigation(
                db,
                investigation_id,
                student_id,
            )

            root = self._require_root(
                db,
                investigation_id,
            )

            metadata = json.loads(
                root["metadata_json"]
            )

            if evidence.question_id != metadata["question_id"]:

                raise ValueError(
                    "Evidence belongs to another question"
                )

            state = json.loads(
                investigation["state_json"] or "{}"
            )

            if state.get("evidence") != evidence.model_dump(
                mode="json"
            ):

                raise ValueError(
                    "Research evidence must be "
                    "persisted before updating the graph"
                )

            root_status = (
                "explored"
                if evidence.status == "sufficient"
                and evidence.cards
                else "unresolved"
            )

            db.execute(
                """
                UPDATE curiosity_nodes
                SET status = ?
                WHERE node_id = ?
                """,
                (
                    root_status,
                    root["node_id"],
                ),
            )

            gap_ids = []

            for missing in evidence.missing_context:

                content = clean_content(missing)

                gap_id = stable_node_id(
                    investigation_id,
                    "research_gap",
                    content,
                )

                self._insert_node(
                    db,
                    node_id=gap_id,
                    investigation_id=investigation_id,
                    parent_node_id=root["node_id"],
                    node_type="research_gap",
                    content=content,
                    origin="research_gap",
                    status="unresolved",
                    metadata={
                        "question_id": evidence.question_id,
                    },
                )

                if gap_id not in gap_ids:

                    gap_ids.append(gap_id)

        return {
            "root_node_id": root["node_id"],
            "root_status": root_status,
            "research_gap_ids": gap_ids,
        }

    def suggest_followup(
        self,
        *,
        investigation_id,
        student_id,
        parent_node_id,
        question,
    ):
        """
        Record an AI-proposed follow-up without
        treating it as a student-selected interest.
        """

        content = clean_content(question)

        if not content.endswith("?"):

            raise ValueError(
                "Follow-up must be a question"
            )

        node_id = stable_node_id(
            investigation_id,
            parent_node_id,
            "followup",
            content,
        )

        with database_connection(self.db_path) as db:

            db.execute("BEGIN IMMEDIATE")

            self._require_investigation(
                db,
                investigation_id,
                student_id,
            )

            parent = self._require_node(
                db,
                investigation_id,
                parent_node_id,
            )

            if parent["status"] not in (
                "explored",
                "unresolved",
            ):

                raise ValueError(
                    "Follow-ups require an explored "
                    "or unresolved parent"
                )

            return self._insert_node(
                db,
                node_id=node_id,
                investigation_id=investigation_id,
                parent_node_id=parent_node_id,
                node_type="question",
                content=content,
                origin="ai_suggested",
                status="suggested",
                metadata={},
            )

    def select_followup(
        self,
        *,
        investigation_id,
        student_id,
        node_id,
    ):
        """
        Record explicit student selection.

        Preserve AI authorship. Selection does not
        turn a generated question into a student-
        authored question.
        """

        with database_connection(self.db_path) as db:

            db.execute("BEGIN IMMEDIATE")

            self._require_investigation(
                db,
                investigation_id,
                student_id,
            )

            node = self._require_node(
                db,
                investigation_id,
                node_id,
            )

            if (
                node["node_type"] != "question"
                or node["parent_node_id"] is None
            ):

                raise ValueError(
                    "Only follow-up questions "
                    "can be selected"
                )

            if node["origin"] != "ai_suggested":

                raise ValueError(
                    "Unsupported follow-up origin"
                )

            if node["status"] == "selected":

                return False

            if node["status"] != "suggested":

                raise ValueError(
                    "Follow-up is not available "
                    "for selection"
                )

            db.execute(
                """
                UPDATE curiosity_nodes
                SET status = 'selected'
                WHERE node_id = ?
                """,
                (node_id,),
            )

        return True

    
    def get_graph(
        self,
        *,
        investigation_id,
        student_id,
    ):

        with database_connection(self.db_path) as db:

            db.execute("BEGIN")

            investigation = self._require_investigation(
                db,
                investigation_id,
                student_id,
            )

            rows = db.execute(
                """
                SELECT *
                FROM curiosity_nodes
                WHERE investigation_id = ?
                ORDER BY created_at, node_id
                """,
                (investigation_id,),
            ).fetchall()

            nodes = []

            for row in rows:

                node = dict(row)

                node["metadata"] = json.loads(
                    node.pop("metadata_json")
                )

                nodes.append(node)

            state = json.loads(
                investigation["state_json"] or "{}"
            )

            evidence = state.get("evidence")

        edges = [
            {
                "from_node_id": node["parent_node_id"],
                "to_node_id": node["node_id"],
                "relationship": "branches_to",
            }
            for node in nodes
            if node["parent_node_id"] is not None
        ]

        root = next(
            (
                node
                for node in nodes
                if node["parent_node_id"] is None
            ),
            None,
        )

        discovery_count = 0

        if root is not None and evidence is not None:

            root_question_id = root["metadata"].get(
                "question_id"
            )

            if root_question_id is None:

                raise ValueError(
                    "Root question has no question ID"
                )

            discoveries = build_discovery_nodes(
                investigation_id=investigation_id,

                root_node_id=root["node_id"],

                root_question_id=root_question_id,

                evidence=evidence,
            )

            nodes.extend(
                discoveries["nodes"]
            )

            edges.extend(
                discoveries["edges"]
            )

            discovery_count = len(
                discoveries["nodes"]
            )

        return {
            "investigation_id": investigation_id,

            "student_id": student_id,

            "investigation_status": investigation["status"],

            "root_node_id": (
                root["node_id"]
                if root is not None
                else None
            ),

            "discovery_count": discovery_count,

            "nodes": nodes,

            "edges": edges,
        }


        with database_connection(self.db_path) as db:

            db.execute("BEGIN")

            investigation = self._require_investigation(
                db,
                investigation_id,
                student_id,
            )

            rows = db.execute(
                """
                SELECT *
                FROM curiosity_nodes
                WHERE investigation_id = ?
                ORDER BY created_at, node_id
                """,
                (investigation_id,),
            ).fetchall()

            nodes = []

            for row in rows:

                node = dict(row)

                node["metadata"] = json.loads(
                    node.pop("metadata_json")
                )

                nodes.append(node)

        edges = [
            {
                "from_node_id": node["parent_node_id"],
                "to_node_id": node["node_id"],
                "relationship": "branches_to",
            }
            for node in nodes
            if node["parent_node_id"] is not None
        ]

        return {
            "investigation_id": investigation_id,
            "student_id": student_id,
            "investigation_status": investigation["status"],
            "nodes": nodes,
            "edges": edges,
        }
