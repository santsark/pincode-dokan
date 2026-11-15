import { useState } from "react";
import { AlertTriangle, ExternalLink, MapPin, Phone, Store, User } from "lucide-react";
import { toast } from "sonner";
import { api, apiError, formatINR } from "@/lib/api";
import { StatusPill } from "@/pages/buyer/OrdersPage";
import { IssueDialog } from "@/components/delivery/IssueDialog";
import { fmt, t } from "@/translations/strings";

const D = t.delivery;

const Stop = ({ icon: Icon, title, name, address, landmark, phone, maps, testId }) => (
  <div data-testid={testId} className="rounded-xl bg-[var(--pd-subtle)] p-3 space-y-1.5 text-sm">
    <p className="text-xs uppercase tracking-wider text-[var(--pd-muted)]">{title}</p>
    <p className="font-semibold flex items-center gap-1.5"><Icon size={15} className="text-[var(--pd-brand)] shrink-0" />{name}</p>
    <p className="flex items-start gap-1.5 break-words"><MapPin size={14} className="mt-0.5 shrink-0 text-[var(--pd-muted)]" />{address}</p>
    {landmark && <p className="text-xs text-[var(--pd-text2)]">{D.landmark}: {landmark}</p>}
    <div className="flex flex-wrap gap-2 pt-1">
      <a href={`tel:+91${phone}`} data-testid={`${testId}-phone`} className="inline-flex items-center gap-1 h-9 px-3 rounded-lg border border-[var(--pd-border)] bg-white text-xs font-semibold"><Phone size={13} /><span className="font-mono">{phone}</span></a>
      <a href={maps} target="_blank" rel="noreferrer" data-testid={`${testId}-maps`} className="inline-flex items-center gap-1 h-9 px-3 rounded-lg border border-[var(--pd-border)] bg-white text-xs font-semibold text-[var(--pd-brand)]"><ExternalLink size={13} />{D.maps}</a>
    </div>
  </div>
);

const OtpForm = ({ o, onDone }) => {
  const [otp, setOtp] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  if (o.otp_locked) return <p data-testid={`otp-locked-${o.id}`} className="text-sm rounded-xl bg-[#FEF2F2] text-[#991B1B] border border-[#FECACA] px-3 py-2">{D.locked}</p>;
  const submit = async (e) => {
    e.preventDefault();
    if (!/^\d{4}$/.test(otp)) return setError(D.errOtp);
    setBusy(true);
    try { const { data } = await api.post(`/delivery/jobs/${o.id}/deliver`, { otp }); toast.success(fmt(D.delivered, { fee: formatINR(data.fee_earned) })); onDone(); }
    catch (err) { setError(apiError(err)); setOtp(""); if (err.response?.status === 423) onDone(); }
    finally { setBusy(false); }
  };
  return (
    <form onSubmit={submit} className="space-y-2">
      <label className="block text-sm font-medium text-[var(--pd-text2)]">{D.otpLabel}</label>
      <div className="flex gap-2">
        <input data-testid={`otp-input-${o.id}`} inputMode="numeric" maxLength={4} value={otp} placeholder={D.otpPh}
          onChange={(e) => { setOtp(e.target.value.replace(/\D/g, "")); setError(""); }} className="pd-input font-mono text-lg tracking-[0.4em] text-center" />
        <button data-testid={`btn-mark-delivered-${o.id}`} disabled={busy} className="pd-btn px-4 shrink-0 bg-[#047857] hover:bg-[#065F46]">{D.markDelivered}</button>
      </div>
      {error && <p data-testid={`otp-error-${o.id}`} role="alert" className="text-sm text-[#991B1B]">{error}</p>}
    </form>
  );
};

export const ActiveJobCard = ({ o, onChange }) => {
  const [issueOpen, setIssueOpen] = useState(false);
  const move = async (status) => {
    try { await api.post(`/orders/${o.id}/status`, { status }); toast.success(D.updated); }
    catch (e) { toast.error(apiError(e)); }
    onChange();
  };
  return (
    <li data-testid={`active-job-${o.id}`} className="pd-card space-y-3 border-[var(--pd-brand)]">
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="font-mono font-semibold">{o.order_number}</p>
          <p className="text-xs text-[var(--pd-muted)]">{o.items.reduce((s, i) => s + i.quantity, 0)} {D.items} · {D.earn} <span className="font-semibold text-[#047857]">{formatINR(o.delivery_fee)}</span></p>
        </div>
        <StatusPill status={o.status} testId={`active-job-status-${o.id}`} />
      </div>
      <Stop testId={`pickup-${o.id}`} icon={Store} title={D.pickup} name={o.pickup.shop_name} address={o.pickup.address} phone={o.pickup.phone} maps={o.pickup.maps_url} />
      <Stop testId={`drop-${o.id}`} icon={User} title={D.drop} name={o.drop.name} address={`${o.drop.address} – ${o.drop.pincode}`} landmark={o.drop.landmark} phone={o.drop.phone} maps={o.drop.maps_url} />
      {o.flagged && <p data-testid={`job-flagged-${o.id}`} className="text-xs text-[#92400E] flex items-center gap-1"><AlertTriangle size={13} />{D.flagged}</p>}
      {o.status === "ready_for_pickup" && <button data-testid={`btn-picked-up-${o.id}`} onClick={() => move("picked_up")} className="pd-btn w-full h-11">{D.pickedUp}</button>}
      {o.status === "picked_up" && <button data-testid={`btn-start-delivery-${o.id}`} onClick={() => move("out_for_delivery")} className="pd-btn w-full h-11">{D.startDelivery}</button>}
      {o.status === "out_for_delivery" && <OtpForm o={o} onDone={onChange} />}
      <button data-testid={`btn-report-issue-${o.id}`} onClick={() => setIssueOpen(true)} className="w-full h-10 rounded-xl border border-[var(--pd-border)] text-sm font-medium text-[var(--pd-text2)] inline-flex items-center justify-center gap-1.5"><AlertTriangle size={14} />{D.reportIssue}</button>
      <IssueDialog open={issueOpen} orderId={o.id} onClose={() => setIssueOpen(false)} onDone={() => { setIssueOpen(false); onChange(); }} />
    </li>
  );
};
