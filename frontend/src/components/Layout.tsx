import React, { useEffect, useState } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import {
  BarChart3,
  Bell,
  Building2,
  CalendarDays,
  ExternalLink,
  FileText,
  Globe,
  LayoutDashboard,
  LogOut,
  Menu,
  Scale,
  Settings,
  ShieldCheck,
  Stamp,
  UserCheck,
  Users,
  X,
} from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { Notification, Role } from "../types";
import { ComplianceBanner } from "./ComplianceBanner";
import { OmniLogo } from "./OmniLogo";

interface NavItem {
  label: string;
  to: string;
  icon: React.ComponentType<{ className?: string }>;
  roles: Role[];
}

const NAV_ITEMS: NavItem[] = [
  { label: "Platform Overview", to: "/platform-admin", icon: Building2, roles: ["PLATFORM_ADMIN"] },
  { label: "Audit Logs", to: "/audit-logs", icon: ShieldCheck, roles: ["PLATFORM_ADMIN", "FIRM_ADMIN"] },
  { label: "Firm Dashboard", to: "/firm-admin", icon: LayoutDashboard, roles: ["FIRM_ADMIN"] },
  { label: "Notary Workbench", to: "/notary", icon: Stamp, roles: ["FIRM_ADMIN", "NOTARY"] },
  { label: "Appointments & Intake", to: "/notary", icon: Stamp, roles: ["RECEPTIONIST"] },
  { label: "Lawyer Workbench", to: "/lawyer", icon: Scale, roles: ["FIRM_ADMIN", "LAWYER"] },
  { label: "Client Portal", to: "/client", icon: UserCheck, roles: ["CLIENT"] },
  { label: "Clients & Intake", to: "/clients", icon: Users, roles: ["FIRM_ADMIN", "NOTARY", "LAWYER", "RECEPTIONIST"] },
  { label: "Calendar", to: "/calendar", icon: CalendarDays, roles: ["FIRM_ADMIN", "NOTARY", "LAWYER", "RECEPTIONIST", "CLIENT"] },
  { label: "Templates & PDFs", to: "/templates", icon: FileText, roles: ["FIRM_ADMIN", "NOTARY", "LAWYER"] },
  { label: "Reports & Exports", to: "/reports", icon: BarChart3, roles: ["FIRM_ADMIN"] },
  { label: "Firm Settings", to: "/settings", icon: Settings, roles: ["FIRM_ADMIN"] },
];

export function Layout({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [notifications, setNotifications] = useState<Notification[]>([]);

  const visibleNav = user ? NAV_ITEMS.filter((item) => item.roles.includes(user.role)) : [];
  const unreadCount = notifications.filter((n) => !n.is_read).length;

  useEffect(() => {
    if (!user || user.role === "PLATFORM_ADMIN") return;
    api
      .get("/notifications/")
      .then((res) => setNotifications(res.data.results || []))
      .catch(() => {});
  }, [user]);

  const markRead = async (id: string) => {
    try {
      await api.patch(`/notifications/${id}/read/`);
      setNotifications((prev) => prev.map((n) => (n.id === id ? { ...n, is_read: true } : n)));
    } catch {}
  };

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  const sidebarContent = (
    <div className="flex h-full flex-col bg-omni-navy text-slate-200">
      <div className="flex h-16 items-center justify-between border-b border-white/10 px-5">
        <OmniLogo variant="light" />
        <button
          onClick={() => setSidebarOpen(false)}
          className="rounded-lg p-1 text-slate-400 hover:bg-white/10 hover:text-white lg:hidden"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      {user && (
        <div className="border-b border-white/10 px-5 py-3">
          <p className="text-[10px] font-bold uppercase tracking-widest text-omni-cyan">
            {user.role.replace(/_/g, " ")}
          </p>
          <p className="truncate text-sm font-semibold text-white">
            {user.tenant_name || "OmniTeckno Platform"}
          </p>
        </div>
      )}

      <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
        {visibleNav.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              onClick={() => setSidebarOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition ${
                  isActive
                    ? "bg-omni-blue text-white shadow-sm shadow-blue-900/40"
                    : "text-slate-300 hover:bg-omni-slate hover:text-white"
                }`
              }
            >
              <Icon className="h-4 w-4 shrink-0" />
              <span>{item.label}</span>
            </NavLink>
          );
        })}

        {user?.tenant_slug && (
          <div className="pt-4">
            <div className="mx-3 mb-2 border-t border-white/10 pt-3 text-[10px] font-bold uppercase tracking-wider text-slate-400">
              Public Portal
            </div>
            <Link
              to={`/public/${user.tenant_slug}`}
              className="flex items-center justify-between gap-2 rounded-lg px-3 py-2 text-xs font-medium text-slate-300 transition hover:bg-omni-slate hover:text-white"
            >
              <span className="flex items-center gap-2">
                <Globe className="h-4 w-4 text-omni-cyan" />
                Booking Directory
              </span>
              <ExternalLink className="h-3.5 w-3.5 text-slate-500" />
            </Link>
          </div>
        )}
      </nav>

      <div className="border-t border-white/10 p-4">
        <div className="mb-3 flex items-center gap-2.5">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-omni-blue/25 text-xs font-bold text-blue-200 ring-1 ring-omni-cyan/30">
            {user?.full_name
              ?.split(" ")
              .map((p) => p[0])
              .join("")
              .slice(0, 2)
              .toUpperCase()}
          </div>
          <div className="min-w-0">
            <p className="truncate text-xs font-bold text-white">{user?.full_name}</p>
            <p className="truncate text-[11px] text-slate-400">{user?.email}</p>
          </div>
        </div>
        <button
          onClick={handleLogout}
          className="flex w-full items-center justify-center gap-2 rounded-lg border border-white/15 bg-white/5 px-3 py-2 text-xs font-semibold text-slate-200 transition hover:bg-rose-600/20 hover:border-rose-400/40 hover:text-rose-200"
        >
          <LogOut className="h-3.5 w-3.5" />
          Sign Out
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen flex-col bg-omni-bg">
      <ComplianceBanner />
      <div className="flex flex-1">
        {/* Desktop Sidebar */}
        <aside className="hidden w-64 shrink-0 lg:block">{sidebarContent}</aside>

        {/* Mobile Sidebar Drawer */}
        {sidebarOpen && (
          <div className="fixed inset-0 z-50 flex lg:hidden">
            <div className="w-64 shrink-0 shadow-2xl">{sidebarContent}</div>
            <div className="flex-1 bg-slate-900/50 backdrop-blur-xs" onClick={() => setSidebarOpen(false)} />
          </div>
        )}

        {/* Main area */}
        <div className="flex min-w-0 flex-1 flex-col">
          <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-slate-200 bg-white/95 px-4 backdrop-blur-sm sm:px-6">
            <div className="flex items-center gap-3">
              <button
                onClick={() => setSidebarOpen(true)}
                className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 lg:hidden"
                aria-label="Open navigation"
              >
                <Menu className="h-5 w-5" />
              </button>
              <div className="hidden sm:block">
                <p className="text-xs font-medium text-slate-500">
                  OmniTeckno Enterprise Suite &middot;{" "}
                  <span className="font-semibold text-omni-navy">
                    {user?.tenant_name || "Global Platform Control"}
                  </span>
                </p>
              </div>
            </div>

            <div className="flex items-center gap-3">
              {user && user.role !== "PLATFORM_ADMIN" && (
                <div className="relative">
                  <button
                    onClick={() => setNotifOpen((v) => !v)}
                    className="relative rounded-lg p-2 text-slate-600 transition hover:bg-slate-100"
                    aria-label="Notifications"
                  >
                    <Bell className="h-5 w-5" />
                    {unreadCount > 0 && (
                      <span className="absolute right-1.5 top-1.5 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-omni-blue px-1 text-[10px] font-bold text-white">
                        {unreadCount}
                      </span>
                    )}
                  </button>
                  {notifOpen && (
                    <div className="absolute right-0 mt-2 w-80 overflow-hidden rounded-xl border border-slate-200 bg-white shadow-elevated">
                      <div className="flex items-center justify-between border-b border-slate-100 bg-slate-50 px-4 py-2.5">
                        <span className="text-xs font-bold text-omni-navy">Notifications</span>
                        <span className="text-[11px] text-slate-500">{unreadCount} unread</span>
                      </div>
                      <div className="max-h-72 overflow-y-auto divide-y divide-slate-100">
                        {notifications.length === 0 ? (
                          <p className="px-4 py-6 text-center text-xs text-slate-500">No notifications yet.</p>
                        ) : (
                          notifications.map((n) => (
                            <div
                              key={n.id}
                              onClick={() => markRead(n.id)}
                              className={`cursor-pointer px-4 py-3 text-xs transition hover:bg-slate-50 ${
                                n.is_read ? "opacity-60" : "bg-blue-50/40"
                              }`}
                            >
                              <p className="font-bold text-slate-800">{n.title}</p>
                              <p className="mt-0.5 text-slate-600">{n.body}</p>
                            </div>
                          ))
                        )}
                      </div>
                    </div>
                  )}
                </div>
              )}

              <a
                href="/api/docs/"
                target="_blank"
                rel="noreferrer"
                className="hidden items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-600 transition hover:bg-slate-50 sm:inline-flex"
              >
                API Docs
                <ExternalLink className="h-3 w-3" />
              </a>
            </div>
          </header>

          <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 lg:px-8">{children}</main>

          <footer className="border-t border-slate-200 bg-white px-6 py-3 text-center text-[11px] text-slate-500">
            &copy; {new Date().getFullYear()} <strong className="text-omni-navy">OmniTeckno / OMNIOS LLC</strong>{" "}
            &middot; OmniNotary &amp; Legal Services (Challenge 17 Prototype) &middot;{" "}
            <a href="https://www.omniteckno.com" target="_blank" rel="noreferrer" className="text-omni-blue hover:underline">
              www.omniteckno.com
            </a>{" "}
            &middot;{" "}
            <a href="https://www.omnios.us" target="_blank" rel="noreferrer" className="text-omni-blue hover:underline">
              www.omnios.us
            </a>
          </footer>
        </div>
      </div>
    </div>
  );
}
