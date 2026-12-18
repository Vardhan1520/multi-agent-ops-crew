import { NavLink, Outlet } from "react-router-dom";
import { api } from "../api.js";
import { useAuth } from "../auth.jsx";
import { usePoll } from "../hooks.js";

const NAV = [
  { to: "/", label: "Dashboard", end: true },
  { to: "/agents", label: "AI Agents" },
  { to: "/tasks", label: "Tasks" },
  { to: "/approvals", label: "Approvals", badge: true },
  { to: "/logs", label: "Communication Logs" },
  { to: "/reports", label: "Reports" },
  { to: "/database", label: "Database Activity" },
  { to: "/settings", label: "Settings" },
];

export default function Layout() {
  const { user, logout } = useAuth();
  const stats = usePoll(() => api.get("/stats"), 5000);
  const pending = stats.data?.pending_approvals || 0;

  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 hidden h-screen w-60 shrink-0 flex-col border-r border-slate-200 bg-white md:flex">
        <div className="flex items-center gap-2 px-5 py-5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-sm font-bold text-white">OC</div>
          <div>
            <div className="text-sm font-semibold text-slate-900">Ops Crew</div>
            <div className="text-[11px] text-slate-400">Multi-agent operations</div>
          </div>
        </div>
        <nav className="flex-1 space-y-0.5 px-3">
          {NAV.map((n) => (
            <NavLink
              key={n.to}
              to={n.to}
              end={n.end}
              className={({ isActive }) =>
                `flex items-center justify-between rounded-lg px-3 py-2 text-sm font-medium transition ${
                  isActive ? "bg-indigo-50 text-indigo-700" : "text-slate-600 hover:bg-slate-100"
                }`
              }
            >
              {n.label}
              {n.badge && pending > 0 && (
                <span className="rounded-full bg-amber-500 px-2 py-0.5 text-[11px] font-semibold text-white">{pending}</span>
              )}
            </NavLink>
          ))}
        </nav>
        <div className="border-t border-slate-200 p-4">
          <div className="truncate text-sm font-medium text-slate-800">{user?.name}</div>
          <div className="truncate text-xs text-slate-400">{user?.email}</div>
          <button onClick={logout} className="mt-2 text-xs font-medium text-indigo-600 hover:underline">
            Sign out
          </button>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        {/* mobile top bar */}
        <header className="flex items-center gap-2 overflow-x-auto border-b border-slate-200 bg-white px-3 py-2 md:hidden">
          {NAV.map((n) => (
            <NavLink
              key={n.to}
              to={n.to}
              end={n.end}
              className={({ isActive }) =>
                `whitespace-nowrap rounded-md px-2.5 py-1 text-xs font-medium ${isActive ? "bg-indigo-50 text-indigo-700" : "text-slate-600"}`
              }
            >
              {n.label}
            </NavLink>
          ))}
        </header>
        <main className="mx-auto w-full max-w-6xl flex-1 p-5 md:p-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
