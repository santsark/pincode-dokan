import { useState } from "react";
import { Check, X, Store, UserCheck } from "lucide-react";
import { toast } from "sonner";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { EmptyState } from "@/components/EmptyState";
import { useApi } from "@/hooks/useApi";
import { api, apiError, fileUrl } from "@/lib/api";
import { t } from "@/translations/strings";

const A = t.admin.approvals;

const Row = ({ label, value }) => (
  <div className="grid grid-cols-[88px_1fr] gap-2 text-sm"><dt className="text-[var(--pd-muted)]">{label}</dt><dd className="min-w-0 break-words">{value || A.none}</dd></div>
);

const SellerCard = ({ item, onApprove, onReject }) => {
  const { user, profile: p } = item;
  return (
    <li data-testid={`approval-card-${user.id}`} className="pd-card space-y-4">
      <div className="flex items-center gap-3">
        <div className="h-14 w-14 shrink-0 rounded-xl overflow-hidden bg-[var(--pd-subtle)] grid place-items-center text-[var(--pd-brand)]">
          {p.shop_photo ? <img src={fileUrl(p.shop_photo)} alt="" className="h-full w-full object-cover" /> : <Store size={22} />}
        </div>
        <div className="min-w-0">
          <p className="font-heading font-semibold text-lg truncate">{p.shop_name}</p>
          <p className="text-xs text-[var(--pd-muted)]">{A.submitted} {new Date(p.submitted_at).toLocaleString("en-IN")}</p>
        </div>
      </div>
      <dl className="space-y-1.5">
        <Row label={A.owner} value={p.owner_name} />
        <Row label={A.mobile} value={`+91 ${user.mobile}`} />
        <Row label={A.address} value={`${p.shop_address}, ${p.shop_pincode}`} />
        <Row label={A.category} value={p.category} />
        <Row label={A.gstin} value={p.gstin} />
        <Row label={A.hours} value={`${p.opening_time}–${p.closing_time}`} />
        <Row label={A.serves} value={p.serviceable_pincodes.join(", ")} />
      </dl>
      <div className="flex gap-2">
        <button data-testid={`btn-admin-approve-${user.id}`} onClick={() => onApprove(user.id)} className="pd-btn flex-1 h-11 inline-flex items-center justify-center gap-1.5"><Check size={16} />{A.approve}</button>
        <button data-testid={`btn-admin-reject-${user.id}`} onClick={() => onReject(user.id)} className="flex-1 h-11 rounded-xl border border-[#FECACA] text-[#991B1B] font-semibold inline-flex items-center justify-center gap-1.5"><X size={16} />{A.reject}</button>
      </div>
    </li>
  );
};

const ApprovalQueue = ({ kind }) => {
  const cfg = KINDS[kind];
  const { data, reload } = useApi(cfg.list);
  const [rejecting, setRejecting] = useState(null);
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");

  const approve = async (id) => {
    try { await api.post(`${cfg.base}/${id}/approve`); toast.success(A.approved); reload(); }
    catch (e) { toast.error(apiError(e)); }
  };
  const reject = async () => {
    if (reason.trim().length < 3) return setError(A.errReason);
    try { await api.post(`${cfg.base}/${rejecting}/reject`, { reason: reason.trim() }); toast.success(A.rejected); setRejecting(null); reload(); }
    catch (e) { setError(apiError(e)); }
  };
  const openReject = (id) => { setRejecting(id); setReason(""); setError(""); };

  return (
    <div className="space-y-4">
      <p className="text-sm text-[var(--pd-text2)]">{A.subtitle}</p>
      {data && !data.length && <EmptyState testId={`approvals-empty-state-${kind}`} icon={UserCheck} title={cfg.empty} body={cfg.emptyBody} />}
      <ul data-testid={`approvals-list-${kind}`} className="grid gap-4 lg:grid-cols-2">
        {data?.map((item) => <cfg.Card key={item.user.id} item={item} onApprove={approve} onReject={openReject} />)}
      </ul>
      <Dialog open={!!rejecting} onOpenChange={(o) => !o && setRejecting(null)}>
        <DialogContent aria-describedby={undefined} data-testid="reject-dialog" className="rounded-2xl w-[calc(100vw-2rem)] max-w-md">
          <DialogHeader><DialogTitle className="font-heading">{A.rejectTitle}</DialogTitle></DialogHeader>
          <label className="block space-y-1.5">
            <span className="text-sm font-medium text-[var(--pd-text2)]">{A.reasonLabel}</span>
            <textarea data-testid="reject-reason-input" rows={3} className="pd-input h-auto py-3" value={reason} onChange={(e) => setReason(e.target.value)} placeholder={A.reasonPh} />
          </label>
          {error && <p data-testid="reject-error" role="alert" className="text-sm text-[#991B1B]">{error}</p>}
          <div className="flex gap-2">
            <button data-testid="reject-cancel-btn" onClick={() => setRejecting(null)} className="h-11 px-4 rounded-xl border border-[var(--pd-border)]">{A.cancel}</button>
            <button data-testid="reject-confirm-btn" onClick={reject} className="flex-1 h-11 rounded-xl bg-[#991B1B] text-white font-semibold">{A.confirmReject}</button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
};

const PartnerCard = ({ item, onApprove, onReject }) => {
  const { user, profile: p } = item;
  return (
    <li data-testid={`approval-card-${user.id}`} className="pd-card space-y-4">
      <div>
        <p className="font-heading font-semibold text-lg truncate">{p.full_name}</p>
        <p className="text-xs text-[var(--pd-muted)]">{A.submitted} {new Date(p.submitted_at).toLocaleString("en-IN")}</p>
      </div>
      <dl className="space-y-1.5">
        <Row label={A.mobile} value={`+91 ${user.mobile}`} />
        <Row label={A.vehicle} value={t.partnerProfile.vehicles[p.vehicle_type]} />
        <Row label={A.reg} value={p.vehicle_reg} />
        <Row label={A.serves} value={p.serviceable_pincodes.join(", ")} />
      </dl>
      <div className="flex gap-2">
        <button data-testid={`btn-admin-approve-${user.id}`} onClick={() => onApprove(user.id)} className="pd-btn flex-1 h-11 inline-flex items-center justify-center gap-1.5"><Check size={16} />{A.approve}</button>
        <button data-testid={`btn-admin-reject-${user.id}`} onClick={() => onReject(user.id)} className="flex-1 h-11 rounded-xl border border-[#FECACA] text-[#991B1B] font-semibold inline-flex items-center justify-center gap-1.5"><X size={16} />{A.reject}</button>
      </div>
    </li>
  );
};

const DecisionHistory = () => {
  const { data } = useApi("/admin/approvals/history");
  if (!data) return null;
  if (!data.length) return <p data-testid="decision-history-empty" className="text-sm text-[var(--pd-muted)]">{t.admin.ops.noHistory}</p>;
  return (
    <ul data-testid="decision-history" className="pd-card divide-y divide-[var(--pd-border)] py-1">
      {data.map((d, i) => (
        <li key={i} className="py-2.5 text-sm flex flex-wrap justify-between gap-x-3 gap-y-0.5">
          <span><b>{d.subject_name}</b> ({t.roles[d.subject_role]}) → <span className="font-semibold text-[var(--pd-brand)]">{d.decision}</span>{d.reason ? ` – ${d.reason}` : ""}</span>
          <span className="text-xs text-[var(--pd-muted)]">{t.admin.ops.by} {d.admin_name} · {new Date(d.at).toLocaleString("en-IN")}</span>
        </li>
      ))}
    </ul>
  );
};

const KINDS = {
  sellers: { list: "/admin/approvals/sellers", base: "/admin/sellers", Card: SellerCard, empty: A.empty, emptyBody: A.emptyBody, label: A.sellersTab },
  partners: { list: "/admin/approvals/partners", base: "/admin/partners", Card: PartnerCard, empty: A.emptyPartners, emptyBody: A.emptyPartnersBody, label: A.partnersTab },
};

export const AdminApprovals = () => {
  const [kind, setKind] = useState("sellers");
  return (
    <div className="space-y-4">
      <div data-testid="approvals-kind-tabs" className="inline-grid grid-cols-3 p-1 rounded-xl bg-[var(--pd-subtle)] border border-[var(--pd-border)]">
        {Object.entries(KINDS).map(([k, cfg]) => (
          <button key={k} data-testid={`approvals-tab-${k}`} onClick={() => setKind(k)}
            className={`px-4 py-2 rounded-lg text-sm font-semibold transition-colors ${kind === k ? "bg-white shadow-sm" : "text-[var(--pd-muted)]"}`}>{cfg.label}</button>
        ))}
        <button data-testid="approvals-tab-history" onClick={() => setKind("history")}
          className={`px-4 py-2 rounded-lg text-sm font-semibold transition-colors ${kind === "history" ? "bg-white shadow-sm" : "text-[var(--pd-muted)]"}`}>{t.admin.ops.historyTab}</button>
      </div>
      {kind === "history" ? <DecisionHistory /> : <ApprovalQueue key={kind} kind={kind} />}
    </div>
  );
};

