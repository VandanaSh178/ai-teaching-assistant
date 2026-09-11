import { useEffect, useRef, useState } from "react";
import client from "../api/client";

export default function Chat() {
  const [documents, setDocuments] = useState([]);
  const [selectedDocIds, setSelectedDocIds] = useState([]);
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);
  const [conversationId, setConversationId] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const bottomRef = useRef(null);

  useEffect(() => {
    client.get("/documents/").then(({ data }) => {
      setDocuments(data.filter((d) => d.status === "ready"));
    });
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const toggleDoc = (id) => {
    setSelectedDocIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const handleAsk = async (e) => {
    e.preventDefault();
    if (!question.trim()) return;
    setError("");
    const userMsg = { role: "user", content: question };
    setMessages((prev) => [...prev, userMsg]);
    setQuestion("");
    setLoading(true);
    try {
      const { data } = await client.post("/chat/ask", {
        question: userMsg.content,
        document_ids: selectedDocIds.length ? selectedDocIds : null,
        conversation_id: conversationId,
        top_k: 5,
      });
      setConversationId(data.conversation_id);
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: data.answer, sources: data.sources, fallback: data.fallback_used },
      ]);
    } catch (err) {
      setError(err.response?.data?.detail || "Something went wrong");
      setMessages((prev) => prev.slice(0, -1)); // roll back optimistic user message on hard failure
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="container" style={{ maxWidth: 900 }}>
      <div className="card" style={{ marginBottom: 16 }}>
        <strong style={{ fontSize: 13, opacity: 0.7 }}>SCOPE QUESTION TO:</strong>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 8 }}>
          {documents.length === 0 && <span style={{ fontSize: 13, opacity: 0.6 }}>No ready documents yet.</span>}
          {documents.map((doc) => (
            <button
              key={doc.id}
              onClick={() => toggleDoc(doc.id)}
              className="btn"
              style={{
                background: selectedDocIds.includes(doc.id) ? "#5b6cff" : "transparent",
                border: "1px solid #3a3e48",
                fontSize: 12,
                padding: "6px 12px",
              }}
            >
              {doc.filename}
            </button>
          ))}
        </div>
        <div style={{ fontSize: 12, opacity: 0.5, marginTop: 6 }}>
          {selectedDocIds.length === 0 ? "Searching across all your accessible documents." : `Searching ${selectedDocIds.length} selected document(s).`}
        </div>
      </div>

      <div className="card" style={{ minHeight: 400, display: "flex", flexDirection: "column" }}>
        <div style={{ flex: 1, overflowY: "auto", maxHeight: 500 }}>
          {messages.map((m, i) => (
            <div key={i} style={{ marginBottom: 18 }}>
              <div style={{ fontSize: 12, opacity: 0.6, marginBottom: 4 }}>
                {m.role === "user" ? "You" : "Assistant"}
                {m.fallback && <span style={{ color: "#fbbf24" }}> · fallback mode</span>}
              </div>
              <div style={{ whiteSpace: "pre-wrap", lineHeight: 1.5 }}>{m.content}</div>
              {m.sources && m.sources.length > 0 && (
                <div style={{ marginTop: 8, fontSize: 12, opacity: 0.7 }}>
                  <strong>Sources:</strong>
                  <ul style={{ paddingLeft: 18 }}>
                    {m.sources.map((s, idx) => (
                      <li key={idx}>
                        [{idx + 1}] {s.filename}{s.page_number ? `, page ${s.page_number}` : ""} — "{s.snippet}"
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          ))}
          {loading && <div style={{ opacity: 0.6, fontSize: 13 }}>Thinking...</div>}
          <div ref={bottomRef} />
        </div>

        {error && <div className="error-text">{error}</div>}

        <form onSubmit={handleAsk} style={{ display: "flex", gap: 8, marginTop: 16 }}>
          <input
            className="input"
            placeholder="Ask a question about your documents..."
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
          />
          <button className="btn" type="submit" disabled={loading}>Ask</button>
        </form>
      </div>
    </div>
  );
}
