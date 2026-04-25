from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from .agent import build_agent, build_draft_interaction, extract_draft_from_tool_trace, handle_direct_tool_request
from .models import ChatRequest, ChatResponse, InteractionCreate, InteractionUpdate
from .store import InteractionStore


store = InteractionStore()
agent = build_agent(store)

app = FastAPI(title="AI-First CRM HCP Module", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def healthcheck() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/interactions")
def list_interactions():
    return [item.model_dump(mode="json") for item in store.list()]


@app.post("/api/interactions/log")
def log_interaction(payload: InteractionCreate):
    created = store.create(payload)
    return created.model_dump(mode="json")


@app.put("/api/interactions/{interaction_id}")
def edit_interaction(interaction_id: str, payload: InteractionUpdate):
    updated = store.update(interaction_id, payload)
    if not updated:
        raise HTTPException(status_code=404, detail="Interaction not found")
    return updated.model_dump(mode="json")


@app.get("/api/tools")
def list_tools():
    return [
        {
            "name": "log_interaction",
            "description": "Capture an HCP interaction from form data or extracted chat content.",
        },
        {
            "name": "edit_interaction",
            "description": "Modify an existing interaction after corrections from the field representative.",
        },
        {
            "name": "fetch_recent_interactions",
            "description": "Retrieve the latest HCP activities to build context before outreach.",
        },
        {
            "name": "suggest_follow_up",
            "description": "Recommend a timely follow-up plan for a selected interaction.",
        },
        {
            "name": "recommend_next_best_action",
            "description": "Suggest the next best action for an HCP based on engagement history.",
        },
    ]


@app.post("/api/agent/chat", response_model=ChatResponse)
def chat_with_agent(payload: ChatRequest):
    result = handle_direct_tool_request(payload.message, store) or agent.invoke(
        {
            "messages": [
                {
                    "type": "human",
                    "content": payload.message,
                }
            ],
            "tool_trace": [],
            "assistant_message": "",
        }
    )
    tool_trace = result.get("tool_trace", [])
    draft_interaction = extract_draft_from_tool_trace(tool_trace) or build_draft_interaction(payload.message)
    return ChatResponse(
        assistant_message=result.get("assistant_message", ""),
        tool_trace=tool_trace,
        interactions=store.list(),
        draft_interaction=draft_interaction,
    )
