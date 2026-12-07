import {
  Activity,
  Bug,
  Code2,
  FlaskConical,
  History,
  LayoutDashboard,
  Moon,
  Sun,
} from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { NavLink } from "react-router-dom";
import type { ThemeMode } from "../hooks/useTheme";
import { apiClient } from "../services/apiClient";
import type { AIStatusResponse, HealthResponse } from "../types/api";

interface LayoutProps {
  theme: ThemeMode;
  onToggleTheme: () => void;
  children: ReactNode;
}

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/review", label: "Code Review", icon: Code2 },
  { to: "/debug", label: "Debugging Assistant", icon: Bug },
  { to: "/tests", label: "Test Generator", icon: FlaskConical },
  { to: "/history", label: "Review History", icon: History },
];

export function Layout({ theme, onToggleTheme, children }: LayoutProps) {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [aiStatus, setAiStatus] = useState<AIStatusResponse | null>(null);

  useEffect(() => {
    let active = true;
    Promise.allSettled([apiClient.getHealth(), apiClient.getAiStatus()]).then(
      ([healthRes, aiRes]) => {
        if (!active) return;
        if (healthRes.status === "fulfilled") setHealth(healthRes.value);
        if (aiRes.status === "fulfilled") setAiStatus(aiRes.value);
      }
    );
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon">
            <Activity size={18} />
          </div>
          <div>
            <div className="brand-title">CodeLens AI</div>
            <div className="brand-subtitle">Review & Debug Platform</div>
          </div>
        </div>

        <nav className="nav-list" aria-label="Primary navigation">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              className={({ isActive }) => `nav-link${isActive ? " active" : ""}`}
            >
              <Icon size={17} />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-footer">
          <button
            type="button"
            className="btn"
            onClick={onToggleTheme}
            aria-label="Toggle color theme"
          >
            {theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}
            <span>{theme === "dark" ? "Light Theme" : "Dark Theme"}</span>
          </button>
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div className="muted" style={{ fontWeight: 500 }}>
            Hybrid Static Analysis + Local Ollama Engineering Workbench
          </div>
          <div className="status-strip">
            <span className="status-pill">
              <span className={`status-dot ${health ? "ok" : "down"}`} />
              API: {health ? "Online" : "Checking"}
            </span>
            <span className="status-pill">
              <span
                className={`status-dot ${
                  health?.checks.database === "ok" ? "ok" : "warn"
                }`}
              />
              DB: {health?.checks.database === "ok" ? "Connected" : "Unavailable"}
            </span>
            <span className="status-pill">
              <span
                className={`status-dot ${
                  aiStatus?.reachable && aiStatus.model_available
                    ? "ok"
                    : aiStatus?.reachable
                    ? "warn"
                    : "down"
                }`}
              />
              AI:{" "}
              {aiStatus
                ? aiStatus.reachable && aiStatus.model_available
                  ? aiStatus.configured_model
                  : "Static Fallback Mode"
                : "Checking"}
            </span>
          </div>
        </header>

        <main className="page-content">{children}</main>
      </div>
    </div>
  );
}
