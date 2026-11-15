import { useState } from "react";
import { Link } from "react-router-dom";
import { ArrowLeft, Search } from "lucide-react";
import { toast } from "sonner";
import { api, apiError, formatINR } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import { StatusPill } from "@/pages/buyer/OrdersPage";
import { ReasonDialog } from "@/components/seller/ReasonDialog";
import { toQuery } from "@/components/admin/AdminOrders";
import { t } from "@/translations/strings";

const X = t.admin.ops;

export const AdminUsers = () => {
  const [f, setF] = useState({ q: "", role: "" });
  const qs = toQuery(f);
  const { data } = useApi(`/admin/users${qs ? `?${qs}` : ""}`);
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-3 gap-2">
        <div className="relative col-span-2"><Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-[var(--pd-muted)]" />
          <input data-testid="users-search-input" className="pd-input h-10 pl-9 text-sm" value={f.q} onChange={(e) => setF({ ...f, q: e.target.value })} placeholder={X.searchUsers} /></div>
        <select data-testid="users-role-filter" className="pd-input h-10 text-sm" value={f.role} onChange={(e) => setF({ ...f, role: e.target.value })}>
          <option value="">{X.role}: {X.all}</option>{["buyer", "seller", "delivery_partner"].map((r) => <option key={r} value={r}>{t.roles[r]}</option>)}
        </select>
      </div>
      {data && !data.length && <p data-testid="users-empty" className="text-sm text-[var(--pd-muted)]">{X.noUsers}</p>}
      <ul data-testid="users-list" className="space-y-2">
        {data?.filter((u) => u.role !== "admin").map((u) => (
          <li key={u.id}><Link to={`/admin/users/${u.id}`} data-testid={`user-row-${u.mobile}`} className="pd-card p-3 flex items-center justify-between gap-3 hover:border-[var(--pd-brand)]">
            <div className="min-w-0"><p className="font-semibold truncate">{u.name}</p><p className="text-xs text-[var(--pd-muted)] font-mono">{u.mobile} · {t.roles[u.role]}</p></div>
            <span data-testid={`user-status-${u.mobile}`} className={`pd-badge border ${u.status === "suspended" ? "bg-[#F5F3FF] text-[#5B21B6] border-[#DDD6FE]" : "bg-[var(--pd-subtle)] border-[var(--pd-border)]"}`}>{t.statuses[u.status]}</span>
          </Link></li>
        ))}
      </ul>
    </div>
  );
};

export const AdminUserDetail = ({ id }) => {
  const { data, setData } = useApi(`/admin/users/${id}`);
  const [open, setOpen] = useState(false);
  if (!data) return null;
  const { user: u, profile: p, orders } = data;
  const post = async (path, body) => {
    try { const { data: res } = await api.post(`/admin/users/${id}/${path}`, body); setData(res); toast.success(X.done); return null; }
    catch (e) { return apiError(e); }
  };
  const rows = p ? Object.entries(p).filter(([k, v]) => v !== null && typeof v !== "object" && !["user_id", "shop_photo"].includes(k)) : [];

  return (
    <div className="space-y-4 max-w-2xl">
      <Link to="/admin/users" className="inline-flex items-center gap-1 text-sm font-semibold text-[var(--pd-brand)]"><ArrowLeft size={16} />{X.users}</Link>
      <section data-testid="user-detail" className="pd-card space-y-2">
        <div className="flex items-start justify-between gap-2">
          <div><p className="font-heading text-xl font-bold">{u.name}</p><p className="text-sm font-mono">{u.mobile}{u.email ? ` · ${u.email}` : ""}</p></div>
          <span data-testid="user-detail-status" className="pd-badge bg-[var(--pd-subtle)] border border-[var(--pd-border)]">{t.roles[u.role]} · {t.statuses[u.status]}</span>
        </div>
        {u.status_reason && <p className="text-sm text-[#5B21B6]">{X.reason}: {u.status_reason}</p>}
        {u.status === "suspended"
          ? <button data-testid="btn-unsuspend-user" onClick={async () => { const e = await post("unsuspend", {}); if (e) toast.error(e); }} className="pd-btn h-11 px-5">{X.unsuspend}</button>
          : <button data-testid="btn-suspend-user" onClick={() => setOpen(true)} className="h-11 px-5 rounded-xl border border-[#FECACA] text-[#991B1B] font-semibold">{X.suspend}</button>}
      </section>
      {p && (
        <section className="pd-card space-y-1 text-sm"><p className="font-heading font-semibold">{X.profile}</p>
          {rows.map(([k, v]) => <p key={k}><span className="text-[var(--pd-muted)]">{k.replace(/_/g, " ")}:</span> {String(v)}</p>)}
          {p.serviceable_pincodes && <p><span className="text-[var(--pd-muted)]">pincodes:</span> {p.serviceable_pincodes.join(", ")}</p>}
        </section>
      )}
      <section className="pd-card space-y-2"><p className="font-heading font-semibold">{X.orderHistory}</p>
        <ul data-testid="user-orders" className="space-y-1.5 text-sm">
          {orders.map((o) => <li key={o.id}><Link to={`/admin/orders/${o.id}`} className="flex items-center justify-between gap-2"><span className="font-mono">{o.order_number}</span><StatusPill status={o.status} /><span>{formatINR(o.grand_total)}</span></Link></li>)}
        </ul>
      </section>
      <ReasonDialog open={open} title={X.suspendTitle} onClose={() => setOpen(false)} onConfirm={async (reason) => { const e = await post("suspend", { reason }); if (!e) setOpen(false); return e; }} />
    </div>
  );
};
