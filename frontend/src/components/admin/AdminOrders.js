import { useState } from "react";
import { Link } from "react-router-dom";
import { Download, Search } from "lucide-react";
import { toast } from "sonner";
import { api, apiError, formatINR } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import { usePincodes } from "@/hooks/usePincodes";
import { StatusPill } from "@/pages/buyer/OrdersPage";
import { t } from "@/translations/strings";

const X = t.admin.ops;
const STATUSES = Object.keys(t.orders.status);
const SEV = { red: "border-l-4 border-l-[#DC2626] bg-[#FEF2F2]", amber: "border-l-4 border-l-[#D97706] bg-[#FFFBEB]" };

export const FlagChips = ({ flags, id }) => (
  <div className="flex flex-wrap gap-1">
    {flags.map((f) => <span key={f} data-testid={`order-flag-${id}-${f}`} className={`pd-badge border ${["not_accepted", "unassigned"].includes(f) ? "bg-[#FEF3C7] text-[#92400E] border-[#FDE68A]" : "bg-[#FEE2E2] text-[#991B1B] border-[#FECACA]"}`}>{X.flags[f]}</span>)}
  </div>
);

export const Filters = ({ f, setF, fields }) => {
  const pincodes = usePincodes();
  const { data: sellers } = useApi(fields.includes("seller") ? "/admin/users?role=seller" : "/pincodes");
  const sel = "pd-input h-10 text-sm";
  return (
    <div data-testid="admin-filters" className="grid grid-cols-2 md:grid-cols-6 gap-2">
      {fields.includes("q") && <div className="relative col-span-2"><Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-[var(--pd-muted)]" />
        <input data-testid="filter-search" className={`${sel} pl-9`} value={f.q || ""} onChange={(e) => setF({ ...f, q: e.target.value })} placeholder={X.search} /></div>}
      {fields.includes("status") && <select data-testid="filter-status" className={sel} value={f.status || ""} onChange={(e) => setF({ ...f, status: e.target.value })}>
        <option value="">{X.status}: {X.all}</option><option value="flagged">{X.flaggedOnly}</option>
        {STATUSES.map((s) => <option key={s} value={s}>{t.orders.status[s]}</option>)}</select>}
      <select data-testid="filter-pincode" className={sel} value={f.pincode || ""} onChange={(e) => setF({ ...f, pincode: e.target.value })}>
        <option value="">{X.pincode}: {X.all}</option>{pincodes.map((p) => <option key={p.pincode} value={p.pincode}>{p.pincode}</option>)}</select>
      {fields.includes("seller") && <select data-testid="filter-seller" className={sel} value={f.seller_id || ""} onChange={(e) => setF({ ...f, seller_id: e.target.value })}>
        <option value="">{X.seller}: {X.all}</option>{(sellers || []).map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select>}
      <input data-testid="filter-date-from" type="date" aria-label={X.from} className={sel} value={f.date_from || ""} onChange={(e) => setF({ ...f, date_from: e.target.value })} />
      <input data-testid="filter-date-to" type="date" aria-label={X.to} className={sel} value={f.date_to || ""} onChange={(e) => setF({ ...f, date_to: e.target.value })} />
    </div>
  );
};

export const toQuery = (f) => new URLSearchParams(Object.entries(f).filter(([, v]) => v)).toString();

export const AdminOrders = () => {
  const [f, setF] = useState({});
  const qs = toQuery(f);
  const { data } = useApi(`/admin/orders${qs ? `?${qs}` : ""}`);

  const exportCsv = async () => {
    try {
      const res = await api.get(`/admin/orders/export${qs ? `?${qs}` : ""}`, { responseType: "blob" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(res.data); a.download = "parar-dokan-orders.csv"; a.click();
    } catch (e) { toast.error(apiError(e)); }
  };

  return (
    <div className="space-y-4">
      <Filters f={f} setF={setF} fields={["q", "status", "seller"]} />
      <div className="flex items-center justify-between">
        <p data-testid="admin-orders-count" className="text-sm text-[var(--pd-muted)]">{data?.length ?? "…"} {X.orders}</p>
        <button data-testid="btn-export-csv" onClick={exportCsv} className="h-10 px-4 rounded-xl border border-[var(--pd-border)] bg-white text-sm font-semibold inline-flex items-center gap-1.5"><Download size={15} />{X.exportCsv}</button>
      </div>
      {data && !data.length && <p data-testid="admin-orders-empty" className="text-sm text-[var(--pd-muted)]">{X.none}</p>}
      <ul data-testid="admin-orders-list" className="space-y-2">
        {data?.map((o) => (
          <li key={o.id}>
            <Link to={`/admin/orders/${o.id}`} data-testid={`admin-order-row-${o.order_number}`} data-severity={o.severity || ""}
              className={`pd-card p-3 grid gap-2 md:grid-cols-[140px_1fr_160px_120px] md:items-center hover:border-[var(--pd-brand)] transition-colors ${SEV[o.severity] || ""}`}>
              <div><p className="font-mono font-semibold">{o.order_number}</p><p className="text-xs text-[var(--pd-muted)]">{new Date(o.created_at).toLocaleString("en-IN")}</p></div>
              <div className="min-w-0 space-y-1"><p className="text-sm truncate">{o.shop_name} → {o.buyer_name} · <span className="font-mono">{o.pincode}</span></p>{!!o.flags.length && <FlagChips flags={o.flags} id={o.order_number} />}</div>
              <StatusPill status={o.status} testId={`admin-order-status-${o.order_number}`} />
              <p className="font-semibold md:text-right">{formatINR(o.grand_total)}</p>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
};
