# AI-First CRM HCP Module

This repository implements Task 1 from the assignment: an AI-first CRM module focused on the HCP `Log Interaction Screen`.

The solution includes:

- A React + Redux frontend with two logging modes:
  - Structured form entry
  - Conversational AI chat entry
- A FastAPI backend
- A LangGraph-based agent
- Groq model integration for `gemma2-9b-it`
- Five CRM sales tools required for the workflow

## Architecture

### Frontend

- `frontend/src/App.jsx`
  - renders the HCP log interaction experience
  - shows the structured form, AI copilot chat, tool execution trace, and interaction timeline
- `frontend/src/store.js`
  - manages global state with Redux Toolkit
  - calls backend APIs for form submission and agent chat

### Backend

- `backend/app/main.py`
  - exposes FastAPI endpoints for interactions, tools, and chat
- `backend/app/store.py`
  - contains an in-memory interaction repository for local demo use
- `backend/app/agent.py`
  - defines the LangGraph workflow
  - binds Groq tools when `GROQ_API_KEY` is available
  - falls back to a deterministic demo responder when no key is configured
- `backend/sql/schema.sql`
  - PostgreSQL schema for replacing the demo store with persistent storage

## LangGraph Agent Role

The LangGraph agent acts as the orchestration layer for HCP engagement workflows. It accepts natural-language input from the sales rep, decides whether tool execution is required, invokes the right tool, and returns a concise CRM-ready response.

This allows the same screen to support:

- manual form submission
- conversational logging
- context retrieval before outreach
- follow-up planning
- record correction after a meeting

## Five Sales Tools

1. `log_interaction`
   - captures HCP interaction data from chat or structured input
   - designed for summarization and entity extraction workflows with the LLM
2. `edit_interaction`
   - updates a previously stored interaction
   - supports corrections to summary, sentiment, products, and next steps
3. `fetch_recent_interactions`
   - retrieves latest activities for a specific HCP or the broader account list
4. `suggest_follow_up`
   - recommends timing and content of next outreach
5. `recommend_next_best_action`
   - suggests the most valuable rep action using recent engagement context

## API Endpoints

- `GET /api/health`
- `GET /api/interactions`
- `POST /api/interactions/log`
- `PUT /api/interactions/{interaction_id}`
- `GET /api/tools`
- `POST /api/agent/chat`

## Local Setup

### Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
set GROQ_API_KEY=your_groq_key
set GROQ_MODEL=gemma2-9b-it
uvicorn app.main:app --reload
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Optional:

```bash
set VITE_API_BASE_URL=http://127.0.0.1:8000/api
```

## Demo Flow For The Assignment Video

Use the following script for the 10-15 minute recording:

1. Open the frontend and explain the two ways to capture an HCP interaction.
2. Submit one interaction through the structured form.
3. Use chat to:
   - log an interaction
   - show recent interactions
   - request a follow-up suggestion
   - ask for the next best action
   - describe an edit and show the updated output
4. Open the backend code and explain:
   - FastAPI route flow
   - LangGraph state flow
   - tool design and how they support life science field reps

## Notes

- The current store is in-memory for demo simplicity. For production, replace it with PostgreSQL or MySQL using the same data contracts.
- A PostgreSQL-ready schema is included in `backend/sql/schema.sql` to show the intended persistence layer.
- The frontend uses Inter via Google Fonts, per the assignment.
- The backend already follows the required FastAPI + LangGraph + Groq structure expected by Task 1.
