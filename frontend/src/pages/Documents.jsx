import { useEffect, useRef, useState } from "react";
import client from "../api/client";

const STATUS_CLASS = {
  ready: "badge-ready",
  processing: "badge-processing",
  failed: "badge-failed",
};

export default function Documents() {
  const [documents, setDocuments] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");
  const fileInputRef = useRef(null);
  const pollRef = useRef(null);

  const fetchDocuments = async () => {
    try {
      const { data } = await client.get("/documents/");
      setDocuments(data);
    } catch (err) {
      console.error(err);
    }
  };

  useEffect(() => {
    fetchDocuments();
    // Poll every 3s so "processing" documents flip to "ready" without a manual refresh.
    pollRef.current = setInterval(fetchDocuments, 3000);
    return () => clearInterval(pollRef.current);
  }, []);

  const handleUpload = async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    setUploading(true);
    setError("");
    const formData = new FormData();
    formData.append("file", file);
    try {
      await client.post("/documents/upload", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      await fetchDocuments();
    } catch (err) {
      setError(err.response?.data?.detail || "Upload failed");
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  const handleDelete = async (id) => {
    if (!confirm("Delete this document? This cannot be undone.")) return;
    await client.delete(`/documents/${id}`);
    fetchDocuments();
  };

  const toggleShare = async (doc) => {
    await client.patch(`/documents/${doc.id}/share?is_shared=${!doc.is_shared}`);
    fetchDocuments();
  };

  return (
    <div className="container">
      <div className="card" style={{ marginBottom: 20 }}>
        <h2>Upload a document</h2>
        <p style={{ opacity: 0.7, fontSize: 14 }}>
          Upload a PDF. It will be text-extracted, chunked, embedded, and indexed automatically.
        </p>
        <input
          ref={fileInputRef}
          type="file"
          accept="application/pdf"
          onChange={handleUpload}
          disabled={uploading}
        />
        {uploading && <p style={{ fontSize: 13, opacity: 0.7 }}>Uploading...</p>}
        {error && <div className="error-text">{error}</div>}
      </div>

      <h3>Your documents</h3>
      {documents.length === 0 && <p style={{ opacity: 0.6 }}>No documents yet. Upload one above.</p>}
      <div style={{ display: "grid", gap: 12 }}>
        {documents.map((doc) => (
          <div key={doc.id} className="card" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <div>
              <div style={{ fontWeight: 600 }}>{doc.filename}</div>
              <div style={{ fontSize: 13, opacity: 0.7, marginTop: 4 }}>
                {doc.num_pages} pages · {doc.num_chunks} chunks
              </div>
              {doc.error_message && <div className="error-text">{doc.error_message}</div>}
            </div>
            <div style={{ display: "flex", gap: 10, alignItems: "center" }}>
              <span className={`badge ${STATUS_CLASS[doc.status] || ""}`}>{doc.status}</span>
              <button className="btn-secondary btn" onClick={() => toggleShare(doc)}>
                {doc.is_shared ? "Unshare" : "Share"}
              </button>
              <button className="btn-secondary btn" onClick={() => handleDelete(doc.id)}>
                Delete
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
