import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth.jsx";
import Layout from "./components/Layout.jsx";
import { FullSpinner } from "./components/ui.jsx";
import Agents from "./pages/Agents.jsx";
import Approvals from "./pages/Approvals.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import DatabaseActivity from "./pages/DatabaseActivity.jsx";
import Login from "./pages/Login.jsx";
import Logs from "./pages/Logs.jsx";
import Reports from "./pages/Reports.jsx";
import Settings from "./pages/Settings.jsx";
import TaskDetail from "./pages/TaskDetail.jsx";
import Tasks from "./pages/Tasks.jsx";

function Protected() {
  const { user, loading } = useAuth();
  if (loading) return <FullSpinner />;
  if (!user) return <Navigate to="/login" replace />;
  return <Layout />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route element={<Protected />}>
        <Route index element={<Dashboard />} />
        <Route path="agents" element={<Agents />} />
        <Route path="tasks" element={<Tasks />} />
        <Route path="tasks/:id" element={<TaskDetail />} />
        <Route path="approvals" element={<Approvals />} />
        <Route path="logs" element={<Logs />} />
        <Route path="reports" element={<Reports />} />
        <Route path="database" element={<DatabaseActivity />} />
        <Route path="settings" element={<Settings />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
