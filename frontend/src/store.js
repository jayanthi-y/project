import { configureStore, createAsyncThunk, createSlice } from "@reduxjs/toolkit";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000/api";

const getDraftFromToolTrace = (toolTrace) => {
  if (!Array.isArray(toolTrace)) {
    return null;
  }

  const reversibleTrace = [...toolTrace].reverse();
  const draftSource = reversibleTrace.find((item) => {
    const interaction = item?.result?.interaction;
    return item?.tool === "log_interaction" && interaction;
  });

  return draftSource?.result?.interaction ?? null;
};

const getDraftInteraction = (payload) => payload?.draft_interaction ?? getDraftFromToolTrace(payload?.tool_trace);

export const fetchInteractions = createAsyncThunk("crm/fetchInteractions", async () => {
  const response = await fetch(`${API_BASE}/interactions`);
  return response.json();
});

export const submitInteraction = createAsyncThunk("crm/submitInteraction", async (payload) => {
  const response = await fetch(`${API_BASE}/interactions/log`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return response.json();
});

export const sendChatMessage = createAsyncThunk("crm/sendChatMessage", async (message) => {
  const response = await fetch(`${API_BASE}/agent/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message }),
  });
  return response.json();
});

const crmSlice = createSlice({
  name: "crm",
  initialState: {
    interactions: [],
    draftInteraction: null,
    chatHistory: [
      {
        role: "assistant",
        content: "Ask me to log an HCP interaction, edit a note, pull recent activity, or suggest a next best action.",
      },
    ],
    toolTrace: [],
    status: "idle",
    chatStatus: "idle",
  },
  reducers: {},
  extraReducers: (builder) => {
    builder
      .addCase(fetchInteractions.fulfilled, (state, action) => {
        state.interactions = action.payload;
        state.status = "succeeded";
      })
      .addCase(submitInteraction.pending, (state) => {
        state.status = "loading";
      })
      .addCase(submitInteraction.fulfilled, (state, action) => {
        state.status = "succeeded";
        state.interactions.unshift(action.payload);
        state.draftInteraction = null;
      })
      .addCase(sendChatMessage.pending, (state, action) => {
        state.chatStatus = "loading";
        state.chatHistory.push({ role: "user", content: action.meta.arg });
      })
      .addCase(sendChatMessage.fulfilled, (state, action) => {
        state.chatStatus = "succeeded";
        state.chatHistory.push({
          role: "assistant",
          content: action.payload.assistant_message,
        });
        state.toolTrace = action.payload.tool_trace;
        state.interactions = action.payload.interactions;
        state.draftInteraction = getDraftInteraction(action.payload);
      });
  },
});

export const store = configureStore({
  reducer: {
    crm: crmSlice.reducer,
  },
});
