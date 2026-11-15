import { useState } from "react";
import { NavLink, Navigate, useParams } from "react-router-dom";
import { UserCheck, ShoppingBag, AlertTriangle, Users, Settings, BarChart3, Hammer } from "lucide-react";
import { AppHeader } from "@/components/AppHeader";
import { EmptyState } from "@/components/EmptyState";
import { AdminApprovals } from "@/components/admin/AdminApprovals";
import { AdminOrders } from "@/components/admin/AdminOrders";
import { AdminOrderDetail } from "@/components/admin/AdminOrderDetail";
import { AdminDisputes, AdminDisputeDetail } from "@/components/admin/AdminDisputes";
import { AdminUsers, AdminUserDetail } from "@/components/admin/AdminUsers";
import { AdminSettings } from "@/components/admin/AdminSettings";
import { AdminAnalytics } from "@/components/admin/AdminAnalytics";

const PAGES = {
  approvals: [AdminApprovals], orders: [AdminOrders, AdminOrderDetail], disputes: [AdminDisputes, AdminDisputeDetail],
  users: [AdminUsers, AdminUserDetail], settings: [AdminSettings], analytics: [AdminAnalytics],
};
import { t } from "@/translations/strings";

const SECTIONS = [
  ["approvals", UserCheck], ["orders", ShoppingBag], ["disputes", AlertTriangle],
  ["users", Users], ["settings", Settings], ["analytics", BarChart3],
];

const SideNav = ({ onNavigate }) => (
  <nav data-testid="admin-sidebar-nav" className="space-y-1 p-3">
    <p className="px-3 pb-2 text-xs uppercase tracking-wider text-[var(--pd-muted)]">{t.admin.console}</p>
    {SECTIONS.map(([key, Icon]) => (
      <NavLink key={key} to={`/admin/${key}`} data-testid={`admin-nav-${key}`} onClick={onNavigate}
        className={({ isActive }) => `flex items-center gap-3 h-11 px-3 rounded-xl text-sm font-medium transition-colors ${
          isActive ? "bg-[var(--pd-brand)] text-white" : "text-[var(--pd-text2)] hover:bg-[var(--pd-subtle)]"}`}>
        <Icon size={18} />{t.admin.nav[key]}
      </NavLink>
    ))}
  </nav>
);

export default function AdminLayout() {
  const { section, itemId } = useParams();
  const [open, setOpen] = useState(false);
  if (!t.admin.nav[section]) return <Navigate to="/admin/approvals" replace />;

  return (
    <div data-testid="admin-console-shell" className="min-h-screen">
      <AppHeader onMenu={() => setOpen(true)} />
      <div className="mx-auto max-w-6xl flex">
        <aside className="hidden md:block w-60 shrink-0 border-r border-[var(--pd-border)] min-h-[calc(100vh-3.5rem)]"><SideNav /></aside>
        {open && (
          <div className="md:hidden fixed inset-0 z-40" data-testid="admin-sidebar-drawer">
            <div className="absolute inset-0 bg-black/30" onClick={() => setOpen(false)} data-testid="admin-sidebar-backdrop" />
            <aside className="pd-slide absolute left-0 top-0 bottom-0 w-64 bg-[var(--pd-canvas)] shadow-xl pt-4"><SideNav onNavigate={() => setOpen(false)} /></aside>
          </div>
        )}
        <main className="flex-1 min-w-0 px-4 py-6 space-y-5">
          <h1 data-testid="admin-page-title" className="font-heading text-2xl sm:text-3xl font-bold">{t.admin.nav[section]}</h1>
          {(() => { const [List, Detail] = PAGES[section] || []; const Page = itemId && Detail ? Detail : List;
            return Page ? <Page id={itemId} /> : <EmptyState testId="admin-empty-page-placeholder" icon={Hammer} title={t.admin.placeholderTitle} body={t.admin.placeholderBody} />; })()}
        </main>
      </div>
    </div>
  );
}
