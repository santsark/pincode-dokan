import { Wallet } from "lucide-react";
import { useApi } from "@/hooks/useApi";
import { formatINR } from "@/lib/api";
import { EmptyState } from "@/components/EmptyState";
import { t } from "@/translations/strings";

const D = t.delivery;

export const EarningsTab = () => {
  const { data } = useApi("/delivery/earnings");
  if (!data) return null;
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-3 gap-2">
        {[["today", D.today], ["week", D.week], ["all_time", D.allTime]].map(([k, label]) => (
          <div key={k} data-testid={`earnings-${k}`} className="pd-card p-3 sm:p-4">
            <p className="text-xs text-[var(--pd-muted)]">{label}</p>
            <p className="font-heading text-lg sm:text-2xl font-bold text-[var(--pd-brand)] mt-1">{formatINR(data[k])}</p>
          </div>
        ))}
      </div>
      {data.deliveries.length ? (
        <ul data-testid="earnings-list" className="pd-card divide-y divide-[var(--pd-border)] py-1">
          {data.deliveries.map((r) => (
            <li key={r.order_number} data-testid={`earning-row-${r.order_number}`} className="flex items-center justify-between gap-2 py-3">
              <div className="min-w-0">
                <p className="font-mono font-semibold text-sm">{r.order_number}</p>
                <p className="text-xs text-[var(--pd-muted)]">{new Date(r.delivered_at).toLocaleString("en-IN")} · {D.payoutPending}</p>
              </div>
              <p className="font-semibold text-[#047857] shrink-0">{formatINR(r.fee)}</p>
            </li>
          ))}
        </ul>
      ) : (
        <EmptyState testId="delivery-empty-earnings-state" icon={Wallet} title={D.payoutsEmpty} body={D.payoutsBody} />
      )}
    </div>
  );
};
