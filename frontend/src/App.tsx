import { Routes, Route } from "react-router-dom";
import Layout from "./components/Layout";
import { useAuth } from "./auth";
import LoginPage from "./pages/LoginPage";
import Dashboard from "./pages/Dashboard";
import WorkflowsPage from "./pages/WorkflowsPage";
import WorkflowBuilderPage from "./pages/WorkflowBuilderPage";
import ExecutionsPage from "./pages/ExecutionsPage";
import ExecutionDetailPage from "./pages/ExecutionDetailPage";
import VariablesPage from "./pages/VariablesPage";

export default function App() {
  const { loading, username } = useAuth();
  if (loading) {
    return <div className="min-h-screen flex items-center justify-center text-slate-400 text-sm">Loading…</div>;
  }
  if (!username) return <LoginPage />;
  return (
    <Layout>
      <Routes>
        <Route path="/" element={<Dashboard />} />
        <Route path="/workflows" element={<WorkflowsPage />} />
        <Route path="/workflows/new" element={<WorkflowBuilderPage />} />
        <Route path="/workflows/:id/edit" element={<WorkflowBuilderPage />} />
        <Route path="/executions" element={<ExecutionsPage />} />
        <Route path="/executions/:id" element={<ExecutionDetailPage />} />
        <Route path="/variables" element={<VariablesPage />} />
      </Routes>
    </Layout>
  );
}
