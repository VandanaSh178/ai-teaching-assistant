import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function Navbar() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  if (!user) return null;

  return (
    <div className="navbar">
      <div style={{ display: "flex", gap: 20, alignItems: "center" }}>
        <strong>🧠 AI Knowledge Assistant</strong>
        <Link to="/">Documents</Link>
        <Link to="/chat">Chat</Link>
      </div>
      <div style={{ display: "flex", gap: 12, alignItems: "center" }}>
        <span style={{ fontSize: 13, opacity: 0.7 }}>{user.email}</span>
        <button
          className="btn btn-secondary"
          onClick={() => {
            logout();
            navigate("/login");
          }}
        >
          Log out
        </button>
      </div>
    </div>
  );
}
