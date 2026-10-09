import { useState } from "react";
import { ClipboardList, Store } from "lucide-react";
import { RoleDashboard } from "@/components/RoleDashboard";
import { EmptyState } from "@/components/EmptyState";
import { FullLoader } from "@/components/ProtectedRoute";
import { SellerProfileForm } from "@/components/seller/SellerProfileForm";
import { ProductList } from "@/components/seller/ProductList";
import { useApi } from "@/hooks/useApi";
import { fileUrl } from "@/lib/api";
import { t } from "@/translations/strings";

const ShopSummary = ({ data, onEdit }) => {
  const p = data.profile;
  return (
    <div className="space-y-3">
      {data.status === "rejected" && (
        <div data-testid="seller-rejection-reason" className="rounded-2xl border border-[#FECACA] bg-white p-4 space-y-3">
          <div>
            <p className="text-xs uppercase tracking-wider text-[#991B1B]">{t.seller.reasonLabel}</p>
            <p className="text-sm mt-1">{p.rejection_reason}</p>
          </div>
          <button data-testid="btn-edit-resubmit" onClick={onEdit} className="pd-btn px-5 h-11">{t.seller.editResubmit}</button>
        </div>
      )}
      <div data-testid="seller-shop-summary" className="pd-card flex items-center gap-3">
        <div className="h-14 w-14 shrink-0 rounded-xl overflow-hidden bg-[var(--pd-subtle)] grid place-items-center text-[var(--pd-brand)]">
          {p.shop_photo ? <img src={fileUrl(p.shop_photo)} alt="" className="h-full w-full object-cover" /> : <Store size={22} />}
        </div>
        <div className="min-w-0">
          <p data-testid="seller-shop-name" className="font-heading font-semibold text-lg truncate">{p.shop_name}</p>
          <p className="text-xs text-[var(--pd-muted)] truncate">{p.category} · {t.seller.hours} {p.opening_time}–{p.closing_time}</p>
        </div>
      </div>
    </div>
  );
};

export default function SellerDashboard() {
  const s = t.seller;
  const { data, reload } = useApi("/seller/dashboard");
  const [editing, setEditing] = useState(false);

  if (!data) return <FullLoader />;
  if (!data.profile || editing) {
    return <SellerProfileForm initial={data.profile} onCancel={data.profile ? () => setEditing(false) : null}
      onSaved={() => { setEditing(false); reload(); }} />;
  }
  return (
    <RoleDashboard data={data} prefix="seller" title={s.title} pincodeLabel={s.servedPincodes} noneText={s.none}
      extra={<ShopSummary data={data} onEdit={() => setEditing(true)} />}
      tabs={[
        { value: "products", label: s.products, content: <ProductList /> },
        { value: "orders", label: s.orders, content: <EmptyState testId="seller-empty-orders-state" icon={ClipboardList} title={s.ordersEmpty} body={s.ordersBody} /> },
      ]} />
  );
}
