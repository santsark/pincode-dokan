import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Check, KeyRound } from "lucide-react";
import { toast } from "sonner";
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription,
  AlertDialogFooter, AlertDialogHeader, AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { api, apiError, formatINR } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import { FullLoader } from "@/components/ProtectedRoute";
import { Totals } from "@/pages/buyer/CartPage";
import { StatusPill } from "@/pages/buyer/OrdersPage";
import { t } from "@/translations/strings";
import { ReportProblem } from "@/components/buyer/ReportProblem";

const O = t.orders;
const EVENT_LABEL = { assigned: O.assigned, reassigned: O.reassigned, resolved: O.resolvedEvt };

const StepTracker = ({ status }) => {
  const idx = O.steps.findIndex(([s]) => s === status);
  return (
    <ol data-testid="order-step-tracker" className="space-y-0">
      {O.steps.map(([key, label], i) => {
        const done = idx >= 0 && i <= idx;
        return (
          <li key={key} data-testid={`step-${key}`} data-done={done} className="flex gap-3">
            <div className="flex flex-col items-center">
              <span className={`h-7 w-7 rounded-full grid place-items-center text-xs font-bold border-2 transition-colors ${done ? "bg-[var(--pd-brand)] border-[var(--pd-brand)] text-white" : "bg-white border-[var(--pd-border)] text-[var(--pd-muted)]"}`}>
                {done ? <Check size={14} /> : i + 1}
              </span>
              {i < O.steps.length - 1 && <span className={`w-0.5 h-6 ${i < idx ? "bg-[var(--pd-brand)]" : "bg-[var(--pd-border)]"}`} />}
            </div>
            <p className={`pt-1 text-sm ${done ? "font-semibold" : "text-[var(--pd-muted)]"} ${i === idx ? "text-[var(--pd-brand)]" : ""}`}>{label}</p>
          </li>
        );
      })}
    </ol>
  );
};

export default function OrderTrackingPage() {
  const { orderId } = useParams();
  const { data: o, reload, setData } = useApi(`/buyer/orders/${orderId}`);
  const [confirm, setConfirm] = useState(false);

  useEffect(() => { const h = setInterval(reload, 15000); return () => clearInterval(h); }, [reload]);
  if (!o) return <FullLoader />;

  const cancel = async () => {
    try { const { data } = await api.post(`/orders/${orderId}/status`, { status: "cancelled_by_buyer" }); setData(data); toast.success(O.cancelled); }
    catch (e) { toast.error(apiError(e)); reload(); }
  };
  const cancelled = o.refund_due;

  return (
    <main className="mx-auto max-w-2xl px-4 py-6 space-y-4">
      <Link to="/buyer/orders" data-testid="tracking-back-link" className="inline-flex items-center gap-1 text-sm font-semibold text-[var(--pd-brand)]"><ArrowLeft size={16} />{O.back}</Link>
      <section className="pd-card space-y-1">
        <div className="flex items-start justify-between gap-2">
          <h1 data-testid="tracking-order-number" className="font-heading text-2xl font-bold font-mono">{o.order_number}</h1>
          <StatusPill status={o.status} testId="tracking-status" />
        </div>
        <p className="text-sm text-[var(--pd-muted)]">{o.shop_name} · {new Date(o.created_at).toLocaleString("en-IN")}</p>
        <p className="text-xs text-[var(--pd-muted)]">{O.autoRefresh}</p>
      </section>

      {o.status === "out_for_delivery" && o.delivery_otp && (
        <section data-testid="tracking-otp-card" className="rounded-2xl border-2 border-[var(--pd-brand)] bg-[#FFF4ED] p-5 text-center space-y-2 pd-rise">
          <p className="inline-flex items-center gap-2 text-sm font-semibold text-[var(--pd-brand)]"><KeyRound size={16} />{O.otp}</p>
          <p data-testid="tracking-otp" className="font-mono text-5xl font-bold tracking-[0.3em]">{o.delivery_otp}</p>
          <p data-testid="tracking-otp-note" className="text-sm text-[var(--pd-text2)]">{O.otpNote}</p>
        </section>
      )}

      {cancelled ? (
        <section data-testid="tracking-cancelled" className="rounded-2xl border border-[#FECACA] bg-[#FEF2F2] p-4 text-sm text-[#991B1B] space-y-1">
          <p className="font-semibold">{O.status[o.status]}</p>
          {o.cancel_reason && <p>{O.reason}: {o.cancel_reason}</p>}
          <p data-testid="tracking-refund-due">{O.refundDue}</p>
        </section>
      ) : (
        <section className="pd-card"><StepTracker status={o.status} /></section>
      )}

      {o.status === "delivered" && <ReportProblem order={o} />}
      {o.status === "placed" && (
        <button data-testid="btn-buyer-cancel-order" onClick={() => setConfirm(true)} className="w-full h-12 rounded-xl border border-[#FECACA] text-[#991B1B] font-semibold bg-white">{O.cancel}</button>
      )}

      <section className="pd-card space-y-3">
        <ul className="text-sm space-y-1">
          {o.items.map((i) => <li key={i.product_id} className="flex justify-between gap-2"><span className="truncate">{i.quantity} × {i.name} ({i.unit})</span><span className="shrink-0">{formatINR(i.line_total)}</span></li>)}
        </ul>
        <div className="border-t border-[var(--pd-border)] pt-3"><Totals q={o} testPrefix="tracking" /></div>
        <p className="text-xs text-[var(--pd-muted)]">{O.deliverTo}: {[o.address.name, o.address.line1, o.address.line2, o.address.landmark].filter(Boolean).join(", ")} – {o.address.pincode}</p>
      </section>

      <section className="pd-card space-y-2">
        <h2 className="font-heading font-semibold">{O.history}</h2>
        <ul data-testid="tracking-history" className="text-xs space-y-1.5">
          {o.history.map((h, i) => (
            <li key={i} className="flex justify-between gap-2"><span>{EVENT_LABEL[h.event] || O.status[h.to_status]} · {O.actor[h.actor_role]}{h.reason ? ` – ${h.reason}` : ""}</span><span className="text-[var(--pd-muted)] shrink-0">{new Date(h.at).toLocaleTimeString("en-IN")}</span></li>
          ))}
        </ul>
      </section>

      <AlertDialog open={confirm} onOpenChange={setConfirm}>
        <AlertDialogContent data-testid="buyer-cancel-dialog" className="rounded-2xl w-[calc(100vw-2rem)] max-w-md">
          <AlertDialogHeader><AlertDialogTitle>{O.cancelConfirm}</AlertDialogTitle><AlertDialogDescription>{O.cancelBody}</AlertDialogDescription></AlertDialogHeader>
          <AlertDialogFooter className="gap-2">
            <AlertDialogCancel data-testid="buyer-cancel-no">{O.cancelNo}</AlertDialogCancel>
            <AlertDialogAction data-testid="buyer-cancel-yes" onClick={cancel} className="bg-[#991B1B] hover:bg-[#7F1D1D]">{O.cancelYes}</AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </main>
  );
}
