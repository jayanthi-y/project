import { useEffect, useState } from "react";
import { useDispatch, useSelector } from "react-redux";

import { fetchInteractions, sendChatMessage, submitInteraction } from "./store";

const defaultForm = {
  hcp_name: "",
  organization: "",
  specialty: "",
  channel: "in_person",
  interaction_date: new Date().toISOString().slice(0, 16),
  summary: "",
  products_discussed: "",
  sentiment: "neutral",
  follow_up_required: false,
  follow_up_date: "",
  next_step: "",
};

const toolLabels = {
  log_interaction: "Log Interaction",
  edit_interaction: "Edit Interaction",
  fetch_recent_interactions: "Fetch Recent Interactions",
  suggest_follow_up: "Suggest Follow-Up",
  recommend_next_best_action: "Recommend Next Best Action",
};

const quickPrompts = [
  "I met Dr. Nair at Apollo Clinic and discussed CardioX patient adherence support. Follow up next week.",
  "Call Dr. Maya Patel from Sunrise Cardiology Center about PulseTrack formulary access and send brochure.",
  "Email Dr. Jonathan Reed and update the last interaction with reimbursement guide details.",
];

const demoToolPrompts = [
  { label: "Log Interaction", prompt: "I met Dr. Nair at Apollo Clinic and discussed CardioX patient adherence support. Follow up next week." },
  { label: "Fetch Recent", prompt: "Show recent interactions." },
  { label: "Edit Interaction", prompt: "Edit latest interaction and change next step to send updated brochure tomorrow." },
  { label: "Suggest Follow-Up", prompt: "Suggest follow up for latest interaction." },
  { label: "Next Best Action", prompt: "What is the next best action for Dr. Maya Patel?" },
];

const toLocalDateTime = (value) => {
  if (!value) {
    return "";
  }

  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) {
    return "";
  }

  return new Date(parsed.getTime() - parsed.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
};

const mapInteractionToForm = (interaction) => {
  if (!interaction) {
    return null;
  }

  return {
    hcp_name: interaction.hcp_name ?? "",
    organization: interaction.organization ?? "",
    specialty: interaction.specialty ?? "",
    channel: interaction.channel ?? "chat",
    interaction_date: toLocalDateTime(interaction.interaction_date) || new Date().toISOString().slice(0, 16),
    summary: interaction.summary ?? "",
    products_discussed: Array.isArray(interaction.products_discussed)
      ? interaction.products_discussed.join(", ")
      : "",
    sentiment: interaction.sentiment ?? "neutral",
    follow_up_required: Boolean(interaction.follow_up_required),
    follow_up_date: toLocalDateTime(interaction.follow_up_date),
    next_step: interaction.next_step ?? "",
  };
};

function App() {
  const dispatch = useDispatch();
  const { interactions, chatHistory, toolTrace, draftInteraction, status, chatStatus } = useSelector((state) => state.crm);
  const [form, setForm] = useState(defaultForm);
  const [chatInput, setChatInput] = useState("");

  useEffect(() => {
    dispatch(fetchInteractions());
  }, [dispatch]);

  useEffect(() => {
    const draftForm = mapInteractionToForm(draftInteraction);
    if (draftForm) {
      setForm(draftForm);
    }
  }, [draftInteraction]);

  const filledDraftFields = [
    form.hcp_name,
    form.organization,
    form.specialty,
    form.summary,
    form.products_discussed,
    form.next_step,
  ].filter(Boolean).length;

  const handleFormChange = (event) => {
    const { name, value, type, checked } = event.target;
    setForm((current) => ({
      ...current,
      [name]: type === "checkbox" ? checked : value,
    }));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    const payload = {
      ...form,
      products_discussed: form.products_discussed
        .split(",")
        .map((item) => item.trim())
        .filter(Boolean),
      interaction_date: new Date(form.interaction_date).toISOString(),
      follow_up_date: form.follow_up_date ? new Date(form.follow_up_date).toISOString() : null,
    };
    await dispatch(submitInteraction(payload));
    setForm(defaultForm);
  };

  const handleChatSubmit = async (event) => {
    event.preventDefault();
    if (!chatInput.trim()) return;
    await dispatch(sendChatMessage(chatInput.trim()));
    setChatInput("");
  };

  const applyQuickPrompt = (prompt) => {
    setChatInput(prompt);
  };

  const clearDraft = () => {
    setForm(defaultForm);
    setChatInput("");
  };

  return (
    <div className="page-shell">
      <header className="hero">
        <div className="hero-copy">
          <p className="eyebrow">Task 1 | AI-First CRM HCP Module</p>
          <h1>Log HCP interactions through a form or an AI copilot chat.</h1>
          <p className="subtitle">
            Built for life science field representatives to capture visit notes, review history, and plan the next best action.
          </p>
          <div className="hero-metrics">
            <div className="metric-card">
              <strong>{interactions.length}</strong>
              <span>Tracked interactions</span>
            </div>
            <div className="metric-card">
              <strong>{toolTrace.length}</strong>
              <span>AI tool actions</span>
            </div>
            <div className="metric-card">
              <strong>{filledDraftFields}/6</strong>
              <span>Draft fields filled</span>
            </div>
          </div>
        </div>
        <div className="hero-card">
          <span>LangGraph Agent</span>
          <strong>5 Sales Tools</strong>
          <p>Groq-powered when `GROQ_API_KEY` is present, with a local fallback for demo mode.</p>
        </div>
      </header>

      <main className="grid">
        <section className="panel">
          <div className="panel-head">
            <div>
              <p className="section-kicker">Structured Entry</p>
              <h2>Log Interaction Screen</h2>
            </div>
            <span className={`badge ${status}`}>{status}</span>
          </div>

          <div className="draft-banner">
            <div>
              <strong>AI draft sync</strong>
              <p>Chat drafts are pushed into the form automatically so reps can review before saving.</p>
            </div>
            <button className="secondary-button" type="button" onClick={clearDraft}>
              Clear draft
            </button>
          </div>

          <form className="form-grid" onSubmit={handleSubmit}>
            <label>
              HCP Name
              <input name="hcp_name" value={form.hcp_name} onChange={handleFormChange} required />
            </label>
            <label>
              Organization
              <input name="organization" value={form.organization} onChange={handleFormChange} required />
            </label>
            <label>
              Specialty
              <input name="specialty" value={form.specialty} onChange={handleFormChange} required />
            </label>
            <label>
              Channel
              <select name="channel" value={form.channel} onChange={handleFormChange}>
                <option value="in_person">In Person</option>
                <option value="call">Call</option>
                <option value="email">Email</option>
                <option value="video">Video</option>
                <option value="chat">Chat</option>
              </select>
            </label>
            <label>
              Interaction Date
              <input
                name="interaction_date"
                type="datetime-local"
                value={form.interaction_date}
                onChange={handleFormChange}
                required
              />
            </label>
            <label>
              Sentiment
              <select name="sentiment" value={form.sentiment} onChange={handleFormChange}>
                <option value="positive">Positive</option>
                <option value="neutral">Neutral</option>
                <option value="follow_up">Needs Follow-Up</option>
                <option value="risk">Risk</option>
              </select>
            </label>
            <label className="span-2">
              Summary
              <textarea name="summary" rows="5" value={form.summary} onChange={handleFormChange} required />
            </label>
            <label className="span-2">
              Products Discussed
              <input
                name="products_discussed"
                value={form.products_discussed}
                onChange={handleFormChange}
                placeholder="CardioX, PulseTrack"
              />
            </label>
            <label className="checkbox">
              <input
                name="follow_up_required"
                type="checkbox"
                checked={form.follow_up_required}
                onChange={handleFormChange}
              />
              Follow-up required
            </label>
            <label>
              Follow-Up Date
              <input name="follow_up_date" type="datetime-local" value={form.follow_up_date} onChange={handleFormChange} />
            </label>
            <label className="span-2">
              Next Step
              <input name="next_step" value={form.next_step} onChange={handleFormChange} />
            </label>
            <button className="primary-button" type="submit">
              Save Interaction
            </button>
          </form>
        </section>

        <section className="panel">
          <div className="panel-head">
            <div>
              <p className="section-kicker">Conversational Entry</p>
              <h2>AI Copilot</h2>
            </div>
            <span className={`badge ${chatStatus}`}>{chatStatus}</span>
          </div>

          <div className="assistant-guide">
            <strong>Try one of these prompts</strong>
            <p>Natural language should extract the doctor, organization, products, and next step into the form.</p>
          </div>

          <div className="demo-actions">
            {demoToolPrompts.map((item) => (
              <button key={item.label} className="demo-action" type="button" onClick={() => applyQuickPrompt(item.prompt)}>
                {item.label}
              </button>
            ))}
          </div>

          <div className="prompt-strip">
            {quickPrompts.map((prompt) => (
              <button key={prompt} className="prompt-chip" type="button" onClick={() => applyQuickPrompt(prompt)}>
                {prompt}
              </button>
            ))}
          </div>

          <div className="chat-window">
            {chatHistory.map((item, index) => (
              <article key={`${item.role}-${index}`} className={`chat-bubble ${item.role}`}>
                <span>{item.role === "assistant" ? "CRM Copilot" : "You"}</span>
                <p>{item.content}</p>
              </article>
            ))}
          </div>

          <form className="chat-compose" onSubmit={handleChatSubmit}>
            <input
              value={chatInput}
              onChange={(event) => setChatInput(event.target.value)}
              placeholder="Example: I met Dr. Nair at Apollo Clinic and discussed CardioX. Follow up next week."
            />
            <button className="primary-button" type="submit">
              Send
            </button>
          </form>

          {draftInteraction ? (
            <div className="draft-hint">
              <p>Latest AI interaction draft has been filled into the form on the left.</p>
              <div className="draft-preview">
                <span>{form.hcp_name || "Unknown HCP"}</span>
                <span>{form.organization || "Organization pending"}</span>
                <span>{form.specialty || "Specialty pending"}</span>
                <span>{form.channel.replace("_", " ")}</span>
              </div>
            </div>
          ) : null}

          <div className="tool-trace">
            <h3>Tool Activity</h3>
            {toolTrace.length === 0 ? (
              <p>No tools executed yet.</p>
            ) : (
              toolTrace.map((item, index) => (
                <div key={`${item.tool}-${index}`} className="trace-card">
                  <strong>{toolLabels[item.tool] ?? item.tool}</strong>
                  <p>{JSON.stringify(item.result)}</p>
                </div>
              ))
            )}
          </div>
        </section>
      </main>

      <section className="panel">
        <div className="panel-head">
          <div>
            <p className="section-kicker">Recent Activity</p>
            <h2>Interaction Timeline</h2>
          </div>
          <span className="badge neutral">{interactions.length} records</span>
        </div>

        <div className="timeline">
          {interactions.map((interaction) => (
            <article key={interaction.id} className="timeline-card">
              <div className="timeline-top">
                <div>
                  <h3>{interaction.hcp_name}</h3>
                  <p>
                    {interaction.specialty} | {interaction.organization}
                  </p>
                </div>
                <span className={`pill ${interaction.sentiment}`}>{interaction.sentiment}</span>
              </div>
              <p>{interaction.summary}</p>
              <div className="meta-row">
                <span>{interaction.channel.replace("_", " ")}</span>
                <span>{new Date(interaction.interaction_date).toLocaleString()}</span>
              </div>
              <div className="tag-row">
                {interaction.products_discussed.map((product) => (
                  <span key={product} className="tag">
                    {product}
                  </span>
                ))}
              </div>
              <p className="next-step">Next step: {interaction.next_step || "Not provided"}</p>
            </article>
          ))}
        </div>
      </section>
    </div>
  );
}

export default App;
