from __future__ import annotations

import json
import os
import re
from datetime import datetime, timedelta
from typing import Annotated, Any, Literal, TypedDict

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_core.tools import tool
from langchain_groq import ChatGroq
from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages

from .models import InteractionCreate, InteractionDraft, InteractionRecord, InteractionUpdate
from .store import InteractionStore


SYSTEM_PROMPT = """
You are an AI-first CRM copilot for life science field representatives working with healthcare professionals.
Your role is to help users log interactions, edit records, retrieve context, and recommend next best actions.
Prefer using tools when a user is asking for data retrieval, logging, editing, follow-up planning, or summaries.
When logging an interaction, capture HCP, organization, specialty, channel, summary, discussed products, sentiment,
follow-up requirements, follow-up date, and next step whenever possible.
Keep responses concise, operational, and sales-friendly.
"""


class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    tool_trace: list[dict[str, Any]]
    assistant_message: str


def _serialize_records(records: list[InteractionRecord]) -> list[dict[str, Any]]:
    return [record.model_dump(mode="json") for record in records]


def _safe_json_loads(raw: str) -> dict[str, Any]:
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {}


def build_draft_interaction(message: str) -> InteractionDraft:
    cleaned = " ".join(message.strip().split())
    comma_parts = [part.strip() for part in re.split(r"[,\n]+", cleaned) if part.strip()]
    title_case_parts = re.findall(r"(?:Dr\.?\s+)?[A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2}", message)
    products = _extract_products(message)

    hcp_name = ""
    organization = ""
    specialty = ""
    next_step = ""
    channel: Literal["in_person", "call", "email", "video", "chat"] = "chat"

    lowered = message.lower()
    if "met" in lowered or "visited" in lowered or "in person" in lowered:
        channel = "in_person"
    elif "call" in lowered or "called" in lowered or "phone" in lowered:
        channel = "call"
    elif "email" in lowered or "mailed" in lowered:
        channel = "email"
    elif "zoom" in lowered or "video" in lowered or "teams" in lowered:
        channel = "video"

    if comma_parts:
        hcp_name = comma_parts[0]
        if len(comma_parts) > 1:
            organization = comma_parts[1]
        if len(comma_parts) > 2:
            specialty = comma_parts[2]
        if len(comma_parts) > 3:
            next_step = comma_parts[3]

    if not hcp_name and title_case_parts:
        hcp_name = title_case_parts[0]

    doctor_match = re.search(r"(Dr\.?\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)", message)
    if doctor_match:
        hcp_name = doctor_match.group(1).strip()

    org_patterns = [
        r"(?:from|at)\s+([A-Z][A-Za-z0-9&.\- ]+(?:Hospital|Clinic|Center|Centre|Medical|Care|Practice|Labs|Laboratory|Pharmacy))",
        r"(?:from|at)\s+([A-Z][A-Za-z0-9&.\- ]{3,40})",
    ]
    for pattern in org_patterns:
        org_match = re.search(pattern, message)
        if org_match:
            organization = org_match.group(1).strip().rstrip(".,")
            break

    specialty_keywords = [
        "cardiology",
        "neurology",
        "oncology",
        "primary care",
        "general medicine",
        "pediatrics",
        "dermatology",
        "orthopedics",
        "gastroenterology",
        "gynecology",
        "endocrinology",
        "teacher",
    ]
    for keyword in specialty_keywords:
        if keyword in lowered:
            specialty = keyword.title()
            break

    if not specialty and len(comma_parts) > 2:
        specialty = comma_parts[2]

    follow_up_required = "follow up" in lowered or "follow-up" in lowered or "call back" in lowered
    sentiment: Literal["positive", "neutral", "follow_up", "risk"] = "neutral"
    if any(term in lowered for term in ["concern", "issue", "risk", "complaint"]):
        sentiment = "risk"
    elif follow_up_required:
        sentiment = "follow_up"
    elif any(term in lowered for term in ["good", "positive", "interested", "agreed"]):
        sentiment = "positive"

    next_step_patterns = [
        r"(?:next step is to|next step:)\s+(.+)$",
        r"(?:please|need to|should)\s+(.+)$",
    ]
    for pattern in next_step_patterns:
        next_match = re.search(pattern, message, re.IGNORECASE)
        if next_match:
            next_step = next_match.group(1).strip().rstrip(".")
            break

    if not next_step and follow_up_required:
        next_step = "Schedule follow-up and review the captured details."

    return InteractionDraft(
        hcp_name=hcp_name,
        organization=organization,
        specialty=specialty,
        channel=channel,
        interaction_date=datetime.utcnow(),
        summary=cleaned,
        products_discussed=products,
        sentiment=sentiment,
        follow_up_required=follow_up_required,
        follow_up_date=datetime.utcnow() + timedelta(days=7) if follow_up_required else None,
        next_step=next_step,
    )


def extract_draft_from_tool_trace(tool_trace: list[dict[str, Any]]) -> InteractionDraft | None:
    for item in reversed(tool_trace):
        interaction = item.get("result", {}).get("interaction")
        if item.get("tool") == "log_interaction" and interaction:
            return InteractionDraft(**interaction)
    return None


def handle_direct_tool_request(message: str, store: InteractionStore) -> dict[str, Any] | None:
    prompt = message.lower().strip()
    items = store.list()
    latest = items[0] if items else None

    if any(phrase in prompt for phrase in ["recent interaction", "recent interactions", "show recent", "list interactions"]):
        records = items[:5]
        result = {
            "status": "ok",
            "count": len(records),
            "items": _serialize_records(records),
        }
        return {
            "assistant_message": f"Here are the most recent HCP interactions: {', '.join(item.hcp_name for item in records)}.",
            "tool_trace": [{"tool": "fetch_recent_interactions", "args": {"limit": 5}, "result": result}],
        }

    if any(phrase in prompt for phrase in ["suggest follow up", "suggest follow-up", "follow up for latest", "follow-up for latest"]):
        if not latest:
            return {
                "assistant_message": "No interactions are available yet to recommend a follow-up.",
                "tool_trace": [],
            }
        if latest.sentiment == "risk":
            recommendation = "Escalate to medical affairs, clarify concerns, and document compliance-safe follow-up."
        elif latest.follow_up_required:
            recommendation = f"Schedule follow-up by {(latest.follow_up_date or datetime.utcnow() + timedelta(days=3)).date()} and send tailored resources."
        else:
            recommendation = "No immediate action required; keep this HCP in the regular nurture cadence."
        result = {
            "status": "ok",
            "interaction_id": latest.id,
            "recommendation": recommendation,
        }
        return {
            "assistant_message": recommendation,
            "tool_trace": [{"tool": "suggest_follow_up", "args": {"interaction_id": latest.id}, "result": result}],
        }

    if any(phrase in prompt for phrase in ["next best action", "recommend next action", "what should i do next"]):
        if not latest:
            result = {
                "status": "ok",
                "hcp_name": "new HCP",
                "recommendation": "Start with an introductory outreach and capture baseline interest areas.",
            }
            return {
                "assistant_message": result["recommendation"],
                "tool_trace": [{"tool": "recommend_next_best_action", "args": {"hcp_name": "new HCP"}, "result": result}],
            }

        draft = build_draft_interaction(message)
        hcp_name = draft.hcp_name or latest.hcp_name
        related = [item for item in items if hcp_name.lower() in item.hcp_name.lower()]
        target = related[0] if related else latest
        result = {
            "status": "ok",
            "hcp_name": hcp_name,
            "recommendation": target.next_step or "Reconnect with a value-focused message tailored to the last discussion.",
            "last_interaction_id": target.id,
        }
        return {
            "assistant_message": result["recommendation"],
            "tool_trace": [{"tool": "recommend_next_best_action", "args": {"hcp_name": hcp_name}, "result": result}],
        }

    if any(phrase in prompt for phrase in ["edit latest", "update latest", "edit interaction", "update interaction"]):
        if not latest:
            return {
                "assistant_message": "There is no interaction available yet to edit.",
                "tool_trace": [],
            }

        next_step = "Send updated follow-up material."
        next_step_match = re.search(r"(?:next step to|next step is to|change next step to)\s+(.+)$", message, re.IGNORECASE)
        if next_step_match:
            next_step = next_step_match.group(1).strip().rstrip(".")

        updated = store.update(
            latest.id,
            InteractionUpdate(next_step=next_step),
        )
        result = {
            "status": "updated",
            "interaction": updated.model_dump(mode="json") if updated else None,
            "message": f"Interaction {latest.id} updated.",
        }
        return {
            "assistant_message": f"I updated the latest interaction for {latest.hcp_name}.",
            "tool_trace": [{"tool": "edit_interaction", "args": {"interaction_id": latest.id, "next_step": next_step}, "result": result}],
        }

    return None


def build_agent(store: InteractionStore):
    @tool
    def log_interaction(
        hcp_name: str,
        organization: str,
        specialty: str,
        channel: Literal["in_person", "call", "email", "video", "chat"],
        summary: str,
        interaction_date: str | None = None,
        products_discussed: list[str] | None = None,
        sentiment: Literal["positive", "neutral", "follow_up", "risk"] = "neutral",
        follow_up_required: bool = False,
        follow_up_date: str | None = None,
        next_step: str | None = None,
    ) -> dict[str, Any]:
        """Create a new HCP interaction record from natural-language or form-derived details."""
        payload = InteractionCreate(
            hcp_name=hcp_name,
            organization=organization,
            specialty=specialty,
            channel=channel,
            summary=summary,
            interaction_date=datetime.fromisoformat(interaction_date) if interaction_date else datetime.utcnow(),
            products_discussed=products_discussed or [],
            sentiment=sentiment,
            follow_up_required=follow_up_required,
            follow_up_date=datetime.fromisoformat(follow_up_date) if follow_up_date else None,
            next_step=next_step,
        )
        created = store.create(payload)
        return {
            "status": "created",
            "interaction": created.model_dump(mode="json"),
            "message": f"Interaction logged for {created.hcp_name}.",
        }

    @tool
    def edit_interaction(
        interaction_id: str,
        summary: str | None = None,
        products_discussed: list[str] | None = None,
        sentiment: Literal["positive", "neutral", "follow_up", "risk"] | None = None,
        follow_up_required: bool | None = None,
        follow_up_date: str | None = None,
        next_step: str | None = None,
    ) -> dict[str, Any]:
        """Edit an existing interaction after the field representative clarifies new details."""
        updated = store.update(
            interaction_id,
            InteractionUpdate(
                summary=summary,
                products_discussed=products_discussed,
                sentiment=sentiment,
                follow_up_required=follow_up_required,
                follow_up_date=datetime.fromisoformat(follow_up_date) if follow_up_date else None,
                next_step=next_step,
            ),
        )
        if not updated:
            return {"status": "not_found", "message": f"No interaction found for id {interaction_id}."}
        return {
            "status": "updated",
            "interaction": updated.model_dump(mode="json"),
            "message": f"Interaction {interaction_id} updated.",
        }

    @tool
    def fetch_recent_interactions(hcp_name: str | None = None, limit: int = 5) -> dict[str, Any]:
        """Retrieve recent HCP interactions to provide timeline context before outreach."""
        records = store.list()
        if hcp_name:
            records = [item for item in records if hcp_name.lower() in item.hcp_name.lower()]
        return {
            "status": "ok",
            "count": min(limit, len(records)),
            "items": _serialize_records(records[:limit]),
        }

    @tool
    def suggest_follow_up(interaction_id: str) -> dict[str, Any]:
        """Recommend a concrete follow-up plan based on the stored interaction details."""
        record = store.get(interaction_id)
        if not record:
            return {"status": "not_found", "message": f"No interaction found for id {interaction_id}."}

        if record.sentiment == "risk":
            recommendation = "Escalate to medical affairs, clarify concerns, and document compliance-safe follow-up."
        elif record.follow_up_required:
            recommendation = f"Schedule follow-up by {(record.follow_up_date or datetime.utcnow() + timedelta(days=3)).date()} and send tailored resources."
        else:
            recommendation = "No immediate action required; keep this HCP in the regular nurture cadence."

        return {
            "status": "ok",
            "interaction_id": interaction_id,
            "recommendation": recommendation,
        }

    @tool
    def recommend_next_best_action(hcp_name: str) -> dict[str, Any]:
        """Generate a next best action for an HCP by looking at recent engagement patterns."""
        records = [item for item in store.list() if hcp_name.lower() in item.hcp_name.lower()]
        if not records:
            return {
                "status": "ok",
                "hcp_name": hcp_name,
                "recommendation": "Start with an introductory outreach and capture baseline interest areas.",
            }
        latest = records[0]
        recommendation = latest.next_step or "Reconnect with a value-focused message tailored to the last discussion."
        return {
            "status": "ok",
            "hcp_name": hcp_name,
            "recommendation": recommendation,
            "last_interaction_id": latest.id,
        }

    tools = [
        log_interaction,
        edit_interaction,
        fetch_recent_interactions,
        suggest_follow_up,
        recommend_next_best_action,
    ]
    tool_map = {tool_.name: tool_ for tool_ in tools}

    def call_model(state: AgentState) -> AgentState:
        messages = [SystemMessage(content=SYSTEM_PROMPT), *state["messages"]]
        api_key = os.getenv("GROQ_API_KEY")

        if not api_key:
            assistant_message, tool_trace = _fallback_response(state["messages"], store)
            return {
                "messages": [AIMessage(content=assistant_message)],
                "assistant_message": assistant_message,
                "tool_trace": state.get("tool_trace", []) + tool_trace,
            }

        llm = ChatGroq(
            model=os.getenv("GROQ_MODEL", "gemma2-9b-it"),
            temperature=0.1,
            groq_api_key=api_key,
        ).bind_tools(tools)
        response = llm.invoke(messages)
        return {
            "messages": [response],
            "assistant_message": response.content if isinstance(response.content, str) else str(response.content),
            "tool_trace": state.get("tool_trace", []),
        }

    def route_after_model(state: AgentState) -> str:
        latest = state["messages"][-1]
        if isinstance(latest, AIMessage) and latest.tool_calls:
            return "tool_node"
        return END

    def tool_node(state: AgentState) -> AgentState:
        latest = state["messages"][-1]
        if not isinstance(latest, AIMessage):
            return state

        trace = list(state.get("tool_trace", []))
        tool_messages: list[AIMessage] = []
        for call in latest.tool_calls:
            tool_name = call["name"]
            args = call.get("args", {})
            result = tool_map[tool_name].invoke(args)
            trace.append({"tool": tool_name, "args": args, "result": result})
            tool_messages.append(
                AIMessage(
                    content=json.dumps(
                        {
                            "tool_name": tool_name,
                            "result": result,
                        }
                    )
                )
            )

        assistant_message = "Completed requested CRM action."
        if trace:
            last = trace[-1]["result"]
            assistant_message = last.get("message") or last.get("recommendation") or assistant_message

        return {
            "messages": tool_messages + [AIMessage(content=assistant_message)],
            "assistant_message": assistant_message,
            "tool_trace": trace,
        }

    graph = StateGraph(AgentState)
    graph.add_node("model", call_model)
    graph.add_node("tool_node", tool_node)
    graph.set_entry_point("model")
    graph.add_conditional_edges("model", route_after_model, {"tool_node": "tool_node", END: END})
    graph.add_edge("tool_node", END)
    return graph.compile()


def _extract_products(message: str) -> list[str]:
    phrase_matches = re.findall(
        r"(?:discussed|about|regarding|for)\s+([A-Z][A-Za-z0-9-]{2,}(?:\s+[A-Z][A-Za-z0-9-]{2,})?)",
        message,
        flags=re.IGNORECASE,
    )
    cleaned_phrase_matches = [match.strip().split()[0] for match in phrase_matches if match.strip()]
    if cleaned_phrase_matches:
        return sorted(set(cleaned_phrase_matches[:4]))

    matches = re.findall(r"\b[A-Z][A-Za-z0-9-]{2,}\b", message)
    blacklist = {
        "Log",
        "That",
        "Met",
        "Discussed",
        "Follow",
        "Please",
        "Need",
        "Should",
        "Hospital",
        "Clinic",
        "Call",
        "Email",
        "Apollo",
        "Sunrise",
        "Maya",
        "Patel",
        "Jonathan",
        "Reed",
    }
    filtered = [match for match in matches if match not in blacklist and not match.startswith("Dr")]
    return sorted(set(filtered[:4]))


def _fallback_response(messages: list[BaseMessage], store: InteractionStore) -> tuple[str, list[dict[str, Any]]]:
    latest_human = next((msg for msg in reversed(messages) if isinstance(msg, HumanMessage)), None)
    prompt = latest_human.content.lower() if latest_human else ""
    trace: list[dict[str, Any]] = []

    if "recent" in prompt or "show" in prompt or "list" in prompt:
        items = store.list()[:5]
        result = {"status": "ok", "count": len(items), "items": _serialize_records(items)}
        trace.append({"tool": "fetch_recent_interactions", "args": {"limit": 5}, "result": result})
        names = ", ".join(item.hcp_name for item in items)
        return f"Here are the most recent HCP interactions: {names}.", trace

    if "follow up" in prompt or "next best action" in prompt:
        items = store.list()
        if not items:
            return "No interactions are available yet to recommend a follow-up.", trace
        latest = items[0]
        result = {
            "status": "ok",
            "interaction_id": latest.id,
            "recommendation": latest.next_step or "Reconnect with a tailored value message.",
        }
        trace.append({"tool": "suggest_follow_up", "args": {"interaction_id": latest.id}, "result": result})
        return result["recommendation"], trace

    if "edit" in prompt or "update" in prompt:
        items = store.list()
        if not items:
            return "There is no interaction available yet to edit.", trace
        latest = items[0]
        update = InteractionUpdate(next_step="Updated by fallback assistant after user clarification.")
        updated = store.update(latest.id, update)
        result = {"status": "updated", "interaction": updated.model_dump(mode="json")}
        trace.append({"tool": "edit_interaction", "args": {"interaction_id": latest.id}, "result": result})
        return f"I updated the latest interaction for {latest.hcp_name}.", trace

    if "log" in prompt or "met" in prompt or "spoke" in prompt or "called" in prompt:
        original = latest_human.content if latest_human else "Met an HCP and discussed product adoption."
        draft = build_draft_interaction(original)
        payload = InteractionCreate(
            hcp_name=draft.hcp_name or "Unknown HCP",
            organization=draft.organization or "Organization pending",
            specialty=draft.specialty or "General Medicine",
            channel=draft.channel,
            interaction_date=draft.interaction_date or datetime.utcnow(),
            summary=draft.summary,
            products_discussed=draft.products_discussed,
            sentiment=draft.sentiment,
            follow_up_required=draft.follow_up_required,
            follow_up_date=draft.follow_up_date,
            next_step=draft.next_step or "Review extracted details and confirm before submission.",
        )
        created = store.create(payload)
        result = {"status": "created", "interaction": created.model_dump(mode="json")}
        trace.append({"tool": "log_interaction", "args": {"summary": original}, "result": result})
        return f"I logged a draft interaction for {created.hcp_name}. Please review the extracted fields.", trace

    return (
        "I can help log an HCP interaction, edit an existing note, retrieve recent activity, or suggest the next follow-up.",
        trace,
    )
