import { useState } from "react";
import { Link } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import { toast } from "sonner";
import { api, apiError, formatINR } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import { StatusPill, CANCELLED } from "@/pages/buyer/OrdersPage";
import { Totals } from "@/pages/buyer/CartPage";
import { ReasonDialog } from "@/components/seller/ReasonDialog";
import { FlagChips } from "@/components/admin/AdminOrders";
import { t } from "@/translations/strings";

const X = t.admin.ops;
const EVENTS = { assigned: t.orders.assigned, reassigned: t.orders.reassigned, resolved: t.orders.resolvedEvt };

const Info = ({ title, p, extra, testId }) => (
  <div data-testid={testId} className="rounded-xl bg-[var(--pd-subtle)] p-3 text-sm space-y-0.5">
    <p className="text-xs uppercase tracking-wider text-[var(--pd-muted)]">{title}</p>
    {p ? <><p className="font-semibold">{p.name}</p><p className="font-mono">{p.mobile}</p>{extra}</> : <p>{X.noPartner}</p>}
  </div>
);

export const AdminOrderDetail = ({ id }) => {
  const { data: o, setData } = useApi(`/admin/orders/${id}`);
  const { data: partners } = useApi("/admin/partners/available");
  const [cancelOpen, setCancelOpen] = useState(false);
  const [partnerId, setPartnerId] = useState("");
  const [note, setNote] = useState("");
  if (!o) return null;

  const act = async (path, body) => {
    try { const { data } = await api.post(`/admin/orders/${id}/${path}`, body); setData(data); toast.success(X.done); return null; }
    catch (e) { toast.error(apiError(e)); return apiError(e); }
  };
  const terminal = o.status === "delivered" || CANCELLED.includes(o.status);
  const canReassign = ["ready_for_pickup", "picked_up", "out_for_delivery"].includes(o.status);

  return (
    <div className="space-y-4 max-w-3xl">
      <Link to="/admin/orders" data-testid="admin-order-back" className="inline-flex items-center gap-1 text-sm font-semibold text-[var(--pd-brand)]"><ArrowLeft size={16} />{X.back}</Link>
      <section className="pd-card space-y-2">
        <div className="flex items-start justify-between gap-2">
          <h2 data-testid="admin-order-number" className="font-heading text-xl font-bold font-mono">{o.order_number}</h2>
          <StatusPill status={o.status} testId="admin-order-status" />
        </div>
        <p className="text-xs text-[var(--pd-muted)]">{new Date(o.created_at).toLocaleString("en-IN")} · {o.payment_status}{o.refund_due ? ` · ${X.refund}${o.refund_amount ? ` ${formatINR(o.refund_amount)}` : ""}` : ""}</p>
        {!!o.flags.length && <FlagChips flags={o.flags} id="detail" />}
        {o.dispute && <Link to={`/admin/disputes/${o.dispute.id}`} data-testid="admin-order-dispute-link" className="text-sm font-semibold text-[var(--pd-brand)]">{X.dispute}: {o.dispute.status} →</Link>}
      </section>
      <section className="grid gap-2 sm:grid-cols-3">
        <Info testId="admin-order-buyer" title={X.buyer} p={o.buyer} extra={<p className="text-xs">{[o.address.line1, o.address.line2, o.address.landmark].filter(Boolean).join(", ")} – {o.address.pincode}</p>} />
        <Info testId="admin-order-seller" title={X.sellerInfo} p={o.seller} extra={<p className="text-xs">{o.seller.shop_name}, {o.seller.shop_address}</p>} />
        <Info testId="admin-order-partner" title={X.partner} p={o.partner} extra={o.partner && <p className="text-xs">{o.partner.vehicle_type}</p>} />
      </section>
      <section className="pd-card space-y-3">
        <p className="font-heading font-semibold">{X.items}</p>
        <ul className="text-sm space-y-1">{o.items.map((i) => <li key={i.product_id} className="flex justify-between gap-2"><span>{i.quantity} × {i.name} ({i.unit}) @ {formatINR(i.unit_price)}</span><span>{formatINR(i.line_total)}</span></li>)}</ul>
        <Totals q={o} testPrefix="admin-order" />
        <p className="text-xs text-[var(--pd-muted)]">{t.admin.ops.commission}: {o.commission_percent}% = {formatINR(o.commission_amount)}</p>
      </section>
      {!!o.issues?.length && (
        <section className="pd-card space-y-1 text-sm"><p className="font-heading font-semibold">{X.issues}</p>
          {o.issues.map((i, k) => <p key={k}>{t.delivery.issueTypes[i.type] || i.type}{i.note ? ` – ${i.note}` : ""} <span className="text-xs text-[var(--pd-muted)]">{new Date(i.at).toLocaleString("en-IN")}</span></p>)}
        </section>
      )}
      <section className="pd-card space-y-3">
        {canReassign && (
          <div className="flex gap-2">
            <select data-testid="reassign-partner-select" className="pd-input h-11 text-sm" value={partnerId} onChange={(e) => setPartnerId(e.target.value)}>
              <option value="">{X.choosePartner}</option>
              {(partners || []).filter((p) => p.id !== o.delivery_partner_id).map((p) => <option key={p.id} value={p.id}>{p.name} ({p.is_online ? X.online : X.offline}) · {p.serviceable_pincodes.join(", ")}</option>)}
            </select>
            <button data-testid="btn-reassign" disabled={!partnerId} onClick={() => act("reassign", { partner_id: partnerId }).then((e) => !e && setPartnerId(""))} className="pd-btn h-11 px-4 shrink-0 disabled:opacity-50">{X.assign}</button>
          </div>
        )}
        <div className="flex gap-2">
          <input data-testid="resolve-note-input" className="pd-input h-11 text-sm" value={note} onChange={(e) => setNote(e.target.value)} placeholder={X.resolveNote} />
          <button data-testid="btn-mark-resolved" onClick={() => act("resolve", { note }).then((e) => !e && setNote(""))} className="h-11 px-4 shrink-0 rounded-xl border border-[var(--pd-border)] bg-white text-sm font-semibold">{X.resolve}</button>
        </div>
        {!terminal && <button data-testid="btn-admin-cancel-order" onClick={() => setCancelOpen(true)} className="w-full h-11 rounded-xl border border-[#FECACA] text-[#991B1B] font-semibold bg-white">{X.cancel}</button>}
      </section>
      <section className="pd-card space-y-2">
        <p className="font-heading font-semibold">{X.history}</p>
        <ul data-testid="admin-order-history" className="text-xs space-y-1.5">
          {o.history.map((h, i) => (
            <li key={i} className="flex flex-wrap justify-between gap-x-3"><span><b>{EVENTS[h.event] || t.orders.status[h.to_status]}</b> · {h.actor_role}{h.reason ? ` – ${h.reason}` : ""}</span><span className="text-[var(--pd-muted)]">{new Date(h.at).toLocaleString("en-IN")}</span></li>
          ))}
        </ul>
      </section>
      <ReasonDialog open={cancelOpen} title={X.cancelTitle} onClose={() => setCancelOpen(false)}
        onConfirm={async (reason) => { const e = await act("cancel", { reason }); if (!e) setCancelOpen(false); return e; }} />
    </div>
  );
};
