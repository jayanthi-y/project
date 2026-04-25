from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_healthcheck():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_log_and_list_interaction():
    payload = {
        "hcp_name": "Dr. Test User",
        "organization": "Demo Clinic",
        "specialty": "Neurology",
        "channel": "video",
        "interaction_date": "2026-04-25T12:00:00",
        "summary": "Discussed a pilot program for patient support and next month follow-up.",
        "products_discussed": ["NeuroOne"],
        "sentiment": "follow_up",
        "follow_up_required": True,
        "follow_up_date": "2026-05-02T12:00:00",
        "next_step": "Send pilot program summary.",
    }
    create_response = client.post("/api/interactions/log", json=payload)
    assert create_response.status_code == 200

    list_response = client.get("/api/interactions")
    assert list_response.status_code == 200
    assert any(item["hcp_name"] == "Dr. Test User" for item in list_response.json())


def test_agent_chat_returns_message():
    response = client.post("/api/agent/chat", json={"message": "Show me the recent interactions."})
    assert response.status_code == 200
    body = response.json()
    assert body["assistant_message"]
    assert isinstance(body["interactions"], list)

