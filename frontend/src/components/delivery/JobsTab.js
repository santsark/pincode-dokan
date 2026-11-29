import { useEffect } from "react";
import { Bike, Package, MapPin, Store } from "lucide-react";
import { toast } from "sonner";
import { api, apiError, formatINR } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import { EmptyState } from "@/components/EmptyState";
import { ActiveJobCard } from "@/components/delivery/ActiveJobCard";
import { t } from "@/translations/strings";

const D = t.delivery;

const PoolCard = ({ j, onAccept }) => (
  <li data-testid={`job-card-${j.id}`} className="pd-card space-y-3">
    <div className="flex items-start justify-between gap-2">
      <div className="min-w-0">
        <p className="text-xs text-[var(--pd-muted)] font-mono">{j.order_number}</p>
        <p className="font-heading font-semibold truncate flex items-center gap-1.5"><Store size={15} className="text-[var(--pd-brand)] shrink-0" />{j.shop_name}</p>
        <p className="text-xs text-[var(--pd-text2)] break-words">{j.shop_address}, {j.shop_pincode}</p>
      </div>
      <div className="text-right shrink-0">
        <p className="text-xs text-[var(--pd-muted)]">{D.earn}</p>
        <p data-testid={`job-fee-${j.id}`} className="font-heading text-xl font-bold text-[#047857]">{formatINR(j.delivery_fee)}</p>
      </div>
    </div>
    <div className="flex items-center justify-between text-sm">
      <span className="flex items-center gap-1.5"><MapPin size={14} className="text-[var(--pd-brand)]" />{D.dropArea}: {j.drop_area} – <span className="font-mono">{j.drop_pincode}</span></span>
      <span className="flex items-center gap-1 text-[var(--pd-muted)]"><Package size={14} />{j.item_count} {D.items}</span>
    </div>
    <button data-testid={`job-accept-${j.id}`} onClick={() => onAccept(j)} className="pd-btn w-full h-11">{D.acceptJob}</button>
  </li>
);

export const JobsTab = ({ approved, online }) => {
  const active = useApi("/delivery/active");
  const pool = useApi(approved ? "/delivery/jobs" : "/delivery/active");
  const refresh = () => { active.reload(); if (approved) pool.reload(); };

  useEffect(() => { const h = setInterval(refresh, 15000); return () => clearInterval(h); }); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (approved && online) pool.reload(); }, [approved, online]); // eslint-disable-line react-hooks/exhaustive-deps

  const accept = async (j) => {
    try { await api.post(`/delivery/jobs/${j.id}/accept`); toast.success(D.accepted); }
    catch (e) { toast.error(apiError(e)); }
    refresh();
  };

  const jobs = approved && online ? pool.data?.jobs || [] : [];
  return (
    <div className="space-y-6">
      {!!active.data?.length && (
        <section className="space-y-3">
          <h2 className="font-heading text-lg font-semibold">{D.active}</h2>
          <ul data-testid="active-jobs-list" className="space-y-3">{active.data.map((o) => <ActiveJobCard key={o.id} o={o} onChange={refresh} />)}</ul>
        </section>
      )}
      <section className="space-y-3">
        <h2 className="font-heading text-lg font-semibold">{D.pool}</h2>
        {!approved || !online ? (
          <EmptyState testId="delivery-offline-state" icon={Bike} title={D.offline} body={approved ? D.offlineHint : D.approvalNeeded} />
        ) : jobs.length ? (
          <ul data-testid="job-pool-list" className="space-y-3">{jobs.map((j) => <PoolCard key={j.id} j={j} onAccept={accept} />)}</ul>
        ) : (
          <EmptyState testId="delivery-empty-jobs-state" icon={Bike} title={D.jobsEmpty} body={D.jobsBody} />
        )}
      </section>
    </div>
  );
};
