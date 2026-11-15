import { toast } from "sonner";
import { Switch } from "@/components/ui/switch";
import { api, apiError } from "@/lib/api";
import { t } from "@/translations/strings";

const D = t.delivery;

export const PartnerSummary = ({ data, onEdit, onChange }) => {
  const p = data.profile;
  const approved = data.status === "approved";
  const toggle = async (v) => {
    try { await api.patch("/delivery/availability", { is_online: v }); onChange(); }
    catch (e) { toast.error(apiError(e)); }
  };
  return (
    <div className="space-y-3">
      {data.status === "rejected" && (
        <div data-testid="partner-rejection-reason" className="rounded-2xl border border-[#FECACA] bg-white p-4 space-y-3">
          <div>
            <p className="text-xs uppercase tracking-wider text-[#991B1B]">{D.reasonLabel}</p>
            <p className="text-sm mt-1">{p.rejection_reason}</p>
          </div>
          <button data-testid="partner-btn-edit-resubmit" onClick={onEdit} className="pd-btn px-5 h-11">{D.editResubmit}</button>
        </div>
      )}
      <div data-testid="partner-availability-card" className="pd-card flex items-center gap-3">
        <span className={`h-3 w-3 rounded-full shrink-0 ${p.is_online ? "bg-[#10B981] animate-pulse" : "bg-[var(--pd-border)]"}`} />
        <div className="min-w-0 flex-1">
          <p data-testid="partner-availability-label" className="font-heading font-semibold">{p.is_online ? D.online : D.offline}</p>
          <p className="text-xs text-[var(--pd-muted)]">{!approved ? D.approvalNeeded : p.is_online ? D.onlineHint : D.offlineHint}</p>
        </div>
        <Switch data-testid="partner-availability-toggle" checked={p.is_online} disabled={!approved && !p.is_online} onCheckedChange={toggle} aria-label={D.availability} />
      </div>
    </div>
  );
};
