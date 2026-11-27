import { lazy } from "react";
import { Link, Navigate, Outlet, Route, Routes, useLocation } from "react-router-dom";
import Layout from "./components/Layout";
import { buttonClass, EmptyState, ErrorState, Skeleton } from "./components/ui";
import { useAuth } from "./context/AuthContext";
import FollowUps from "./pages/FollowUps";
import Inbox from "./pages/Inbox";
import Leads from "./pages/Leads";
import Login from "./pages/Login";
import Outreach from "./pages/Outreach";
import Settings from "./pages/Settings";

// Loaded on demand because they bring in the chart library.
const Dashboard = lazy(() => import("./pages/Dashboard"));
const Analytics = lazy(() => import("./pages/Analytics"));

export function RequireAuth() {
  const { status, error, retry } = useAuth();
  const location = useLocation();
  if (status === "loading") return <div className="mx-auto max-w-md p-8"><Skeleton label="Checking your session" /></div>;
  if (status === "error") return <ErrorState error={error} onRetry={retry} />;
  if (status === "out") return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  return <Outlet />;
}

function NotFound() {
  return <EmptyState title="Page not found" action={<Link to="/" className={buttonClass()}>Go to dashboard</Link>} />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route element={<RequireAuth />}>
        <Route element={<Layout />}>
          <Route index element={<Dashboard />} />
          <Route path="leads" element={<Leads />} />
          <Route path="outreach" element={<Outreach />} />
          <Route path="inbox" element={<Inbox />} />
          <Route path="follow-ups" element={<FollowUps />} />
          <Route path="analytics" element={<Analytics />} />
          <Route path="settings" element={<Settings />} />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Route>
    </Routes>
  );
}
