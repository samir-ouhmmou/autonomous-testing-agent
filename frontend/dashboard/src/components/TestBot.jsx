import { useEffect, useRef, useState } from "react";
import { api } from "../api.js";

const QUICK_PROMPTS = [
  "Donne-moi 3 cas limites a tester",
  "Explique pourquoi un test echoue",
  "Comment ameliorer mon objectif Playwright ?",
  "Aide-moi sur un test unitaire Java/JS",
];

const INITIAL_MESSAGE = {
  role: "assistant",
  content:
    "Salut ! Je suis TestBot, ton assistant QA. Pose-moi une question sur tes tests web Playwright, ton code Java/JavaScript ou ton depot GitHub.",
};

export default function TestBot({ open, setOpen, contextText }) {
  const [messages, setMessages] = useState([INITIAL_MESSAGE]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const endRef = useRef(null);

  useEffect(() => {
    if (open) {
      endRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [messages, open]);

  async function sendMessage(text) {
    const trimmed = (text || "").trim();
    if (!trimmed || loading) return;

    const nextMessages = [...messages, { role: "user", content: trimmed }];
    setMessages(nextMessages);
    setInput("");
    setError("");
    setLoading(true);

    try {
      const apiMessages = nextMessages.slice(-12).map((m) => ({
        role: m.role,
        content: m.content,
      }));
      const res = await api.chatWithTestBot({
        messages: apiMessages,
        context: contextText || undefined,
      });
      setMessages((prev) => [...prev, { role: "assistant", content: res.reply }]);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  function handleSubmit(e) {
    e.preventDefault();
    sendMessage(input);
  }

  return (
    <>
      {open && (
        <aside className="testbot-drawer" aria-label="Chatbot TestBot">
          <div className="testbot-header">
            <div className="row">
              <div className="dot ok" />
              <div>
                <div style={{ fontWeight: 700, fontSize: "0.94rem" }}>TestBot</div>
                <div className="muted" style={{ fontSize: "0.72rem" }}>
                  Assistant IA QA
                </div>
              </div>
            </div>
            <div className="row">
              <button
                type="button"
                className="btn ghost small"
                onClick={() => {
                  setMessages([INITIAL_MESSAGE]);
                  setError("");
                }}
              >
                Effacer
              </button>
              <button
                type="button"
                className="btn ghost small"
                onClick={() => setOpen(false)}
                aria-label="Fermer TestBot"
              >
                ✕
              </button>
            </div>
          </div>

          <div className="testbot-messages">
            {messages.map((msg, idx) => (
              <div key={idx} className={`bubble ${msg.role}`}>
                {msg.content}
              </div>
            ))}
            {loading && <div className="bubble assistant muted">TestBot reflechit...</div>}
            {error && <div className="alert error" style={{ marginBottom: 0 }}>{error}</div>}
            <div ref={endRef} />
          </div>

          <div className="quick-chips">
            {QUICK_PROMPTS.map((q) => (
              <button
                key={q}
                type="button"
                className="chip-btn"
                disabled={loading}
                onClick={() => sendMessage(q)}
              >
                {q}
              </button>
            ))}
          </div>

          <form className="testbot-input" onSubmit={handleSubmit}>
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Pose une question a TestBot..."
              disabled={loading}
            />
            <button type="submit" className="btn small" disabled={loading || !input.trim()}>
              Envoyer
            </button>
          </form>
        </aside>
      )}

      <button
        type="button"
        className="testbot-fab"
        onClick={() => setOpen((v) => !v)}
        aria-label="Ouvrir TestBot"
      >
        <span className="dot ok" />
        <span>{open ? "Fermer TestBot" : "TestBot"}</span>
      </button>
    </>
  );
}
