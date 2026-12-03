"""HTTP acceptance coverage with real persistence and mocked hosted agents."""
from fastapi.testclient import TestClient
from unittest.mock import patch

from api.main import create_app
from api.orchestration.preparation import prepare_investigation
from api.storage.classroom_store import DEMO_CLASSROOM_ID
from api.storage.learning_store import DEMO_TEACHER_ID

from test_investigation_preparation import db_path, prepare
from test_persistent_graph import persistent_agent_mocks

ALEX = "student_demo_001"
JORDAN = "student_demo_002"
TOKENS = {"teacher": "teacher-token-for-test", ALEX: "alex-token-for-testing",
          JORDAN: "jordan-token-for-testing"}


def headers(identity):
    return {"Authorization": "Bearer " + TOKENS[identity]}


def app_for(db_path, tmp_path):
    return create_app(db_path=db_path, checkpoint_root=tmp_path / "api-checkpoints",
                      demo_tokens=TOKENS)


def test_access_boundaries(db_path, tmp_path):
    with TestClient(app_for(db_path, tmp_path)) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/me").status_code == 401
        assert client.get("/classrooms", headers=headers(ALEX)).status_code == 403
        assert client.get(f"/students/{JORDAN}/profile", headers=headers(ALEX)).status_code == 404
        assert client.get(f"/students/{ALEX}/profile", headers=headers(ALEX)).status_code == 200
        assert client.post("/investigations", headers=headers(ALEX),
                           json={"student_id": JORDAN}).status_code == 403
        assert client.get("/investigations/unknown", headers=headers(ALEX)).status_code == 404
        assert client.get(f"/classrooms/{DEMO_CLASSROOM_ID}/insights",
                          headers=headers("teacher")).status_code == 200


def test_http_workflow_recovers_and_reviews(db_path, tmp_path):
    state = prepare(db_path)
    app = app_for(db_path, tmp_path)
    def submit(client, view, selection, activity=False):
        interaction = view["interaction"]
        body = {"request_id": interaction["request_id"], "action": "select",
                "selection_id": selection}
        if activity:
            body.update(action="submit_response",
                        activity_id=interaction["data"]["activity"]["activity_id"])
        response = client.post(f"/investigations/{state.investigation_id}/respond",
                               headers=headers(ALEX), json=body)
        assert response.status_code == 200, response.text
        return response.json()

    with persistent_agent_mocks(state), patch("api.main.prepare_investigation", return_value=state):
        with TestClient(app) as client:
            response = client.post("/investigations", headers=headers(ALEX), json={"student_id": ALEX})
            assert response.status_code == 201, response.text
            view = response.json()
            assert view["interaction"]["kind"] == "question"
            url = f"/investigations/{state.investigation_id}"
            assert client.get(url, headers=headers(JORDAN)).status_code == 404
            old = view["interaction"]["request_id"]
            view = submit(client, view, "question_1")
            stale = client.post(url + "/respond", headers=headers(ALEX),
                json={"request_id": old, "action": "select", "selection_id": "question_1"})
            assert stale.status_code == 409
            view = submit(client, view, "prediction_1")
            assert view["interaction"]["kind"] == "activity"
            assert "answer_key" not in str(view)
            assert "answer_justification" not in str(view)
            assert "feedback_by_option" not in str(view)
            saved_request = view["interaction"]["request_id"]

        with TestClient(app_for(db_path, tmp_path)) as client:
            view = client.get(url, headers=headers(ALEX)).json()
            assert view["interaction"]["request_id"] == saved_request
            view = submit(client, view, "a", activity=True)
            view = submit(client, view, "b", activity=True)
            view = submit(client, view, "thinking_changed")
            view = submit(client, view, "finish")
            assert view["stage"] == "awaiting_teacher_review"
            assert view["interaction"] is None
            assert client.get("/teacher/reviews", headers=headers(ALEX)).status_code == 403
            teacher_view = client.get(url, headers=headers("teacher")).json()
            assert teacher_view["interaction"]["kind"] == "teacher_review"
            response = client.post(f"/teacher/reviews/{state.investigation_id}/decision",
                headers=headers("teacher"), json={
                    "request_id": teacher_view["interaction"]["request_id"],
                    "decision": "edited", "edited_guidance": "Use short, clear examples.",
                })
            assert response.status_code == 200, response.text
            assert response.json()["status"] == "completed"
            assert client.get(url, headers=headers(ALEX)).json()["status"] == "completed"
            profile = client.get(f"/students/{ALEX}/profile", headers=headers("teacher")).json()
            assert profile["learning"]["teacher_guidance"]["version"] == 1
            assert client.get(url + "/graph", headers=headers(ALEX)).status_code == 200
