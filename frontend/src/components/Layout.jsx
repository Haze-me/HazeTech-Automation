import {
  BarChart3, CalendarClock, LayoutDashboard, LogOut, Menu, MessagesSquare, Moon, Send, Settings, Sun, Users, X,
} from "lucide-react";
import { Suspense, useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import { useToast } from "../context/ToastContext";
import { Skeleton } from "./ui";

const NAV = [
  ["/", "Dashboard", LayoutDashboard],
  ["/leads", "Leads", Users],
  ["/outreach", "Outreach", Send],
  ["/inbox", "WhatsApp Inbox", MessagesSquare],
  ["/follow-ups", "Follow-ups", CalendarClock],
  ["/analytics", "Analytics", BarChart3],
  ["/settings", "Settings", Settings],
];

function Brand() {
  return (
    <div className="flex items-center gap-2.5">
      <img src="/favicon.svg" alt="" className="size-8" />
      <div className="leading-tight">
        <p className="text-sm font-semibold text-white">HazeTech</p>
        <p className="text-xs text-slate-400">Automation</p>
      </div>
    </div>
  );
}

function Sidebar({ onNavigate }) {
  const { user, logout } = useAuth();
  const toast = useToast();
  return (
    <div className="flex h-full flex-col bg-sidebar px-3 py-4">
      <div className="px-2"><Brand /></div>
      <nav className="mt-6 flex-1 space-y-1 overflow-y-auto" aria-label="Main">
        {NAV.map(([to, label, Icon]) => (
          <NavLink key={to} to={to} end={to === "/"} onClick={onNavigate}
            className={({ isActive }) => `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium ${isActive ? "bg-emerald-500/15 text-emerald-300" : "text-slate-300 hover:bg-white/5 hover:text-white"}`}>
            <Icon className="size-4.5" aria-hidden="true" />{label}
          </NavLink>
        ))}
      </nav>
      <div className="border-t border-white/10 px-2 pt-3">
        <p className="truncate text-sm font-medium text-white">{user.full_name}</p>
        <p className="truncate text-xs text-slate-400">{user.email}</p>
        <button type="button" onClick={() => logout().catch((e) => toast.error(e.message))}
          className="mt-2 flex items-center gap-2 py-1.5 text-sm text-slate-300 hover:text-white">
          <LogOut className="size-4" aria-hidden="true" />Sign out
        </button>
      </div>
    </div>
  );
}

export default function Layout() {
  const [open, setOpen] = useState(false);
  const { isDark, setTheme } = useTheme();
  return (
    <div className="min-h-dvh lg:pl-60">
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:rounded focus:bg-surface focus:p-2">Skip to content</a>
      <aside className="fixed inset-y-0 left-0 hidden w-60 lg:block"><Sidebar /></aside>
      {open && (
        <div className="fixed inset-0 z-40 lg:hidden" onKeyDown={(e) => e.key === "Escape" && setOpen(false)}>
          <button type="button" className="absolute inset-0 bg-slate-950/60" aria-label="Close menu" onClick={() => setOpen(false)} />
          <aside className="relative h-full w-64 max-w-[80%]">
            <Sidebar onNavigate={() => setOpen(false)} />
            <button type="button" autoFocus className="absolute top-4 right-3 text-white" aria-label="Close menu" onClick={() => setOpen(false)}><X className="size-5" /></button>
          </aside>
        </div>
      )}
      <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-line bg-surface/95 px-4 backdrop-blur lg:px-8">
        <div className="flex items-center gap-3">
          <button type="button" className="lg:hidden" aria-label="Open menu" onClick={() => setOpen(true)}><Menu className="size-5" /></button>
          <span className="text-sm font-semibold lg:hidden">HazeTech Automation</span>
          <span className="hidden text-sm text-muted lg:block">Business acquisition &amp; client relationships</span>
        </div>
        <button type="button" onClick={() => setTheme(isDark ? "light" : "dark")} className="rounded-lg p-2 text-muted hover:bg-subtle"
          aria-label={isDark ? "Switch to light mode" : "Switch to dark mode"}>
          {isDark ? <Sun className="size-4.5" /> : <Moon className="size-4.5" />}
        </button>
      </header>
      <main id="main" className="mx-auto max-w-7xl p-4 lg:p-8">
        <Suspense fallback={<Skeleton rows={6} />}><Outlet /></Suspense>
      </main>
    </div>
  );
}
