import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { CheckCircle2, CreditCard, XCircle } from "lucide-react";
import { toast } from "sonner";
import { api, apiError, formatINR } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import { useCart } from "@/context/CartContext";
import { FullLoader } from "@/components/ProtectedRoute";
import { Totals } from "@/pages/buyer/CartPage";
import { t } from "@/translations/strings";

const P = t.payment;

const Success = ({ order }) => (
  <div data-testid="payment-success" className="pd-card space-y-4 pd-rise">
    <div className="flex items-center gap-3 text-[#065F46]"><CheckCircle2 size={28} /><h1 className="font-heading text-2xl font-bold">{P.successTitle}</h1></div>
    <div className="grid grid-cols-2 gap-3">
      <div className="rounded-xl bg-[var(--pd-subtle)] p-3"><p className="text-xs text-[var(--pd-muted)]">{P.orderId}</p><p data-testid="order-number" className="font-mono font-semibold">{order.order_number}</p></div>
      <div className="rounded-xl bg-[var(--pd-subtle)] p-3"><p className="text-xs text-[var(--pd-muted)]">{P.otp}</p><p data-testid="order-otp" className="font-mono font-semibold text-lg tracking-widest">{order.delivery_otp}</p></div>
    </div>
    <p className="text-xs text-[var(--pd-muted)]">{P.otpHint}</p>
    <Totals q={order} testPrefix="order" />
    <Link to="/buyer/orders" data-testid="view-orders-link" className="pd-btn w-full inline-flex items-center justify-center">{P.viewOrders}</Link>
  </div>
);

export default function PaymentPage() {
  const { paymentId } = useParams();
  const navigate = useNavigate();
  const { refresh } = useCart();
  const { data: payment, setData } = useApi(`/buyer/payments/${paymentId}`);
  const [order, setOrder] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  if (!payment) return <FullLoader />;

  const simulate = async (outcome) => {
    setBusy(true); setError("");
    try {
      const { data } = await api.post(`/buyer/payments/${paymentId}/mock-complete`, { outcome });
      setData({ ...payment, status: data.status === "paid" ? "paid" : "failed" });
      if (data.order) { setOrder(data.order); refresh(); }
    } catch (e) { setError(apiError(e)); setData({ ...payment, status: "failed" }); } finally { setBusy(false); }
  };
  const retry = async () => {
    setBusy(true);
    try { const { data } = await api.post("/buyer/checkout", { address_id: payment.address_id }); navigate(`/buyer/pay/${data.payment_id}`, { replace: true }); setError(""); }
    catch (e) { toast.error(apiError(e)); navigate("/buyer/cart"); } finally { setBusy(false); }
  };

  return (
    <main className="mx-auto max-w-md px-4 py-6 space-y-4">
      {order ? <Success order={order} /> : (
        <div data-testid="mock-payment-screen" className="pd-card space-y-5">
          <div className="flex items-center gap-3"><CreditCard size={24} className="text-[var(--pd-brand)]" /><h1 className="font-heading text-2xl font-bold">{P.title}</h1></div>
          <p data-testid="mock-payment-note" className="text-sm rounded-xl bg-[#FEF3C7] text-[#92400E] border border-[#FDE68A] px-3 py-2">{P.mockNote}</p>
          <div className="rounded-xl bg-[var(--pd-subtle)] p-4">
            <p className="text-xs text-[var(--pd-muted)]">{P.payTo} {payment.shop_name}</p>
            <p data-testid="payment-amount" className="font-heading text-3xl font-bold text-[var(--pd-brand)]">{formatINR(payment.amount)}</p>
          </div>
          {payment.status === "pending" && (
            <div className="grid gap-2">
              <button data-testid="btn-simulate-success" disabled={busy} onClick={() => simulate("success")} className="pd-btn w-full bg-[#047857] hover:bg-[#065F46]">{busy ? P.processing : P.success}</button>
              <button data-testid="btn-simulate-failure" disabled={busy} onClick={() => simulate("failure")} className="h-12 w-full rounded-xl border border-[#FECACA] text-[#991B1B] font-semibold">{P.failure}</button>
            </div>
          )}
          {payment.status === "failed" && (
            <div data-testid="payment-failed" className="space-y-3">
              <div className="flex items-start gap-2 text-[#991B1B]"><XCircle size={20} className="shrink-0 mt-0.5" />
                <div><p className="font-semibold">{P.failedTitle}</p><p className="text-sm">{error || P.failedBody}</p></div>
              </div>
              <button data-testid="btn-retry-payment" disabled={busy} onClick={retry} className="pd-btn w-full">{P.retry}</button>
              <Link to="/buyer/cart" data-testid="back-to-cart-link" className="block text-center text-sm font-semibold text-[var(--pd-brand)]">{P.backToCart}</Link>
            </div>
          )}
          {payment.status === "paid" && <p data-testid="payment-already-done" className="text-sm">{P.alreadyDone} <Link to="/buyer/orders" className="font-semibold text-[var(--pd-brand)]">{P.viewOrders}</Link></p>}
        </div>
      )}
    </main>
  );
}
