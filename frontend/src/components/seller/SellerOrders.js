import { useEffect, useState } from "react";
import { ClipboardList } from "lucide-react";
import { toast } from "sonner";
import { api, apiError } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import { EmptyState } from "@/components/EmptyState";
import { SellerOrderCard } from "@/components/seller/SellerOrderCard";
import { ReasonDialog } from "@/components/seller/ReasonDialog";
import { t } from "@/translations/strings";

const S = t.sellerOrders;
const GROUPS = {
  new: ["placed"], accepted: ["accepted"], ready: ["ready_for_pickup"],
  completed: ["picked_up", "out_for_delivery", "delivered"],
  cancelled: ["rejected_by_seller", "cancelled_by_buyer", "cancelled_by_seller", "cancelled_auto", "cancelled_by_admin"],
};

export const SellerOrders = () => {
  const { data, reload } = useApi("/seller/orders");
  const [tab, setTab] = useState("new");
  const [pending, setPending] = useState(null);

  useEffect(() => { const h = setInterval(reload, 15000); return () => clearInterval(h); }, [reload]);

  const move = async (o, status, reason) => {
    try { await api.post(`/orders/${o.id}/status`, { status, reason }); toast.success(S.updated); reload(); return null; }
    catch (e) { reload(); return apiError(e); }
  };
  const act = async (o, status) => { const err = await move(o, status); if (err) toast.error(err); };
  const confirmReason = async (reason) => { const err = await move(pending.o, pending.status, reason); if (!err) setPending(null); return err; };

  const list = (data || []).filter((o) => GROUPS[tab].includes(o.status));
  return (
    <div className="space-y-4">
      <div data-testid="seller-order-tabs" className="flex gap-2 overflow-x-auto pb-1 -mx-4 px-4">
        {Object.keys(GROUPS).map((k) => {
          const count = (data || []).filter((o) => GROUPS[k].includes(o.status)).length;
          return (
            <button key={k} data-testid={`seller-orders-tab-${k}`} onClick={() => setTab(k)}
              className={`shrink-0 h-9 px-3 rounded-full text-sm font-medium border transition-colors ${tab === k ? "bg-[var(--pd-brand)] text-white border-[var(--pd-brand)]" : "bg-white border-[var(--pd-border)] text-[var(--pd-text2)]"}`}>
              {S.tabs[k]}{count > 0 && <span className="ml-1.5 opacity-80">{count}</span>}
            </button>
          );
        })}
      </div>
      {data && !list.length && <EmptyState testId="seller-empty-orders-state" icon={ClipboardList} title={S.empty} body={S.emptyBody} />}
      <ul data-testid="seller-orders-list" className="space-y-3">
        {list.map((o) => <SellerOrderCard key={o.id} o={o} onAction={act} onReason={(ord, status) => setPending({ o: ord, status })} />)}
      </ul>
      <ReasonDialog open={!!pending} title={pending?.status === "rejected_by_seller" ? S.rejectTitle : S.cancelTitle}
        onClose={() => setPending(null)} onConfirm={confirmReason} />
    </div>
  );
};
