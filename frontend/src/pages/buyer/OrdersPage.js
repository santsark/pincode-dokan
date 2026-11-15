import { Link } from "react-router-dom";
import { Receipt } from "lucide-react";
import { useApi } from "@/hooks/useApi";
import { formatINR } from "@/lib/api";
import { EmptyState } from "@/components/EmptyState";
import { FullLoader } from "@/components/ProtectedRoute";
import { t } from "@/translations/strings";

const O = t.orders;

export const CANCELLED = ["rejected_by_seller", "cancelled_by_buyer", "cancelled_by_seller", "cancelled_auto", "cancelled_by_admin"];
export const StatusPill = ({ status, testId }) => (
  <span data-testid={testId} className={`pd-badge border ${CANCELLED.includes(status) ? "bg-[#FEF2F2] text-[#991B1B] border-[#FECACA]" : status === "delivered" ? "bg-[#ECFDF5] text-[#065F46] border-[#A7F3D0]" : "bg-[#FFF4ED] text-[var(--pd-brand)] border-[#FED7AA]"}`}>
    {O.status[status] || status}
  </span>
);

const OrderCard = ({ o }) => (
  <li><Link to={`/buyer/orders/${o.id}`} data-testid={`order-card-${o.order_number}`} className="pd-card space-y-3 block hover:border-[var(--pd-brand)] transition-colors">
    <div className="flex items-start justify-between gap-2">
      <div className="min-w-0">
        <p className="font-mono font-semibold">{o.order_number}</p>
        <p className="text-xs text-[var(--pd-muted)]">{o.shop_name} · {new Date(o.created_at).toLocaleString("en-IN")}</p>
      </div>
      <StatusPill status={o.status} testId={`order-status-${o.order_number}`} />
    </div>
    <ul className="text-sm text-[var(--pd-text2)] space-y-0.5">
      {o.items.map((i) => <li key={i.product_id} className="flex justify-between gap-2"><span className="truncate">{i.quantity} × {i.name} ({i.unit})</span><span className="shrink-0">{formatINR(i.line_total)}</span></li>)}
    </ul>
    <div className="flex items-center justify-between border-t border-[var(--pd-border)] pt-2 text-sm">
      <span className="text-[var(--pd-brand)] font-semibold">{O.track} →</span>
      <span className="font-semibold">{O.total} <span data-testid={`order-total-${o.order_number}`} className="text-[var(--pd-brand)]">{formatINR(o.grand_total)}</span></span>
    </div>
    <p className="text-xs text-[var(--pd-muted)]">{O[o.payment_status] || o.payment_status}{o.refund_due ? ` · ${O.refundDue}` : ""}</p>
  </Link></li>
);

export default function OrdersPage() {
  const { data } = useApi("/buyer/orders");
  if (!data) return <FullLoader />;
  return (
    <main className="mx-auto max-w-2xl px-4 py-6 space-y-4">
      <h1 className="font-heading text-2xl sm:text-3xl font-bold">{O.title}</h1>
      {data.length ? <ul data-testid="orders-list" className="space-y-3">{data.map((o) => <OrderCard key={o.id} o={o} />)}</ul>
        : <EmptyState testId="orders-empty-state" icon={Receipt} title={O.empty} body={O.emptyBody} />}
    </main>
  );
}
