import { MapPin, Phone } from "lucide-react";
import { formatINR } from "@/lib/api";
import { StatusPill } from "@/pages/buyer/OrdersPage";
import { t } from "@/translations/strings";

const S = t.sellerOrders;

const Actions = ({ o, onAction, onReason }) => {
  const btn = "h-10 px-4 rounded-xl text-sm font-semibold";
  const danger = `${btn} border border-[#FECACA] text-[#991B1B] bg-white`;
  if (o.status === "placed") return (
    <div className="flex gap-2">
      <button data-testid={`order-accept-${o.id}`} onClick={() => onAction(o, "accepted")} className={`${btn} flex-1 bg-[var(--pd-brand)] text-white`}>{S.accept}</button>
      <button data-testid={`order-reject-${o.id}`} onClick={() => onReason(o, "rejected_by_seller")} className={`${danger} flex-1`}>{S.reject}</button>
    </div>
  );
  if (o.status === "accepted" || o.status === "ready_for_pickup") return (
    <div className="flex gap-2 flex-wrap">
      {o.status === "accepted" && <button data-testid={`order-ready-${o.id}`} onClick={() => onAction(o, "ready_for_pickup")} className={`${btn} flex-1 bg-[var(--pd-brand)] text-white`}>{S.ready}</button>}
      <button data-testid={`order-cancel-${o.id}`} onClick={() => onReason(o, "cancelled_by_seller")} className={`${danger} flex-1`}>{S.cancel}</button>
    </div>
  );
  return null;
};

export const SellerOrderCard = ({ o, onAction, onReason }) => {
  const a = o.address;
  const masked = !a.line1;
  return (
    <li data-testid={`seller-order-${o.id}`} className="pd-card space-y-3">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="font-mono font-semibold">{o.order_number}</p>
          <p className="text-xs text-[var(--pd-muted)]">{new Date(o.created_at).toLocaleString("en-IN")}</p>
        </div>
        <StatusPill status={o.status} testId={`seller-order-status-${o.id}`} />
      </div>
      <ul className="text-sm space-y-0.5">
        {o.items.map((i) => <li key={i.product_id} className="flex justify-between gap-2"><span className="truncate"><b>{i.quantity}</b> × {i.name} ({i.unit})</span><span className="shrink-0">{formatINR(i.line_total)}</span></li>)}
      </ul>
      <div data-testid={`seller-order-address-${o.id}`} className="rounded-xl bg-[var(--pd-subtle)] p-3 text-sm space-y-1">
        <p className="flex items-start gap-2"><MapPin size={14} className="mt-0.5 shrink-0 text-[var(--pd-brand)]" />
          {masked ? `${S.area}: ${a.area_name} – ${a.pincode}` : `${a.name}, ${[a.line1, a.line2, a.landmark].filter(Boolean).join(", ")} – ${a.pincode}`}</p>
        <p className="flex items-center gap-2"><Phone size={14} className="shrink-0 text-[var(--pd-brand)]" /><span data-testid={`seller-order-phone-${o.id}`} className="font-mono">{a.phone}</span></p>
        {masked && o.status === "placed" && <p className="text-xs text-[var(--pd-muted)]">{S.phoneHidden}</p>}
      </div>
      <div className="flex items-center justify-between text-sm">
        {o.status === "placed" ? <span data-testid={`seller-order-accept-by-${o.id}`} className="text-xs text-[#92400E]">{S.acceptBy} {new Date(o.accept_by).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" })}</span>
          : o.refund_due ? <span className="text-xs text-[#991B1B]">{S.refundDue}{o.cancel_reason ? ` · ${o.cancel_reason}` : ""}</span> : <span />}
        <span className="font-semibold">{S.total} <span data-testid={`seller-order-total-${o.id}`} className="text-[var(--pd-brand)]">{formatINR(o.grand_total)}</span></span>
      </div>
      <Actions o={o} onAction={onAction} onReason={onReason} />
    </li>
  );
};
