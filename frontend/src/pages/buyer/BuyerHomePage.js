import { useEffect, useState } from "react";
import { MapPin, Search, Store } from "lucide-react";
import { api, formatINR } from "@/lib/api";
import { usePincodes } from "@/hooks/usePincodes";
import { useApi } from "@/hooks/useApi";
import { useAuth } from "@/context/AuthContext";
import { StatusBanner } from "@/components/StatusBanner";
import { EmptyState } from "@/components/EmptyState";
import { FullLoader } from "@/components/ProtectedRoute";
import { PincodeSetter } from "@/components/buyer/PincodeSetter";
import { SellerCard } from "@/components/buyer/SellerCard";
import { ProductCard } from "@/components/buyer/ProductCard";
import { useCart } from "@/context/CartContext";
import { t } from "@/translations/strings";

const GlobalResults = ({ q }) => {
  const [items, setItems] = useState(null);
  useEffect(() => {
    const h = setTimeout(() => api.get("/buyer/search", { params: { q } }).then((r) => setItems(r.data)).catch(() => setItems([])), 250);
    return () => clearTimeout(h);
  }, [q]);
  if (!items) return null;
  if (!items.length) return <p data-testid="global-search-empty" className="text-sm text-[var(--pd-muted)]">{t.buyer.searchEmpty}</p>;
  return (
    <ul data-testid="global-search-results" className="grid gap-3 sm:grid-cols-2">
      {items.map((p) => <ProductCard key={p.id} p={p} shopName={p.shop_name} />)}
    </ul>
  );
};

export default function BuyerHomePage() {
  const { user, updateUser } = useAuth();
  const { refresh } = useCart();
  const pincodes = usePincodes();
  const { data: home, setData } = useApi("/buyer/home");
  const [changing, setChanging] = useState(false);
  const [q, setQ] = useState("");

  if (!home) return <FullLoader />;
  const onSaved = (data) => { setData(data); setChanging(false); updateUser({ selected_pincode: data.selected_pincode }); refresh(); };
  const area = pincodes.find((p) => p.pincode === home.selected_pincode);

  if (!home.selected_pincode) {
    return (
      <main className="mx-auto max-w-xl px-4 py-8 space-y-5">
        <div data-testid="buyer-pincode-gate" className="pd-card pd-rise space-y-4">
          <span className="h-11 w-11 grid place-items-center rounded-xl bg-[#FFF4ED] text-[var(--pd-brand)]"><MapPin size={22} /></span>
          <div>
            <h1 className="font-heading text-2xl font-bold">{t.buyer.gateTitle}</h1>
            <p className="text-sm text-[var(--pd-text2)] mt-1">{t.buyer.gateBody}</p>
          </div>
          <PincodeSetter onSaved={onSaved} />
        </div>
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-5xl px-4 py-6 space-y-6">
      <StatusBanner status={user.status === "suspended" ? "suspended" : null} testId="buyer-account-status-banner" />
      <section className="pd-card pd-rise space-y-4">
        <div className="flex items-start gap-3">
          <span className="h-10 w-10 shrink-0 grid place-items-center rounded-xl bg-[#FFF4ED] text-[var(--pd-brand)]"><MapPin size={20} /></span>
          <div className="min-w-0 flex-1">
            <p className="text-xs uppercase tracking-wider text-[var(--pd-muted)]">{t.buyer.deliverTo}</p>
            <p data-testid="buyer-active-pincode-text" className="font-heading text-xl font-semibold truncate">
              {home.selected_pincode}{area ? ` · ${area.area_name}` : ""}
            </p>
            {home.delivery_fee != null && (
              <p data-testid="buyer-delivery-fee" className="text-sm text-[var(--pd-text2)]">
                {t.buyer.deliveryFee}: <span className="font-semibold text-[var(--pd-brand)]">{formatINR(home.delivery_fee)}</span>
              </p>
            )}
          </div>
          <button data-testid="btn-toggle-pincode" onClick={() => setChanging(!changing)} className="text-sm font-semibold text-[var(--pd-brand)] shrink-0">
            {changing ? t.buyer.close : t.buyer.change}
          </button>
        </div>
        {changing && <PincodeSetter current={home.selected_pincode} onSaved={onSaved} />}
      </section>
      <div className="relative">
        <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-[var(--pd-muted)]" />
        <input data-testid="buyer-global-search" className="pd-input pl-9" value={q} onChange={(e) => setQ(e.target.value)} placeholder={t.buyer.searchPh} />
      </div>
      <section className="space-y-3">
        <h2 className="font-heading text-lg font-semibold">{q.trim() ? t.buyer.results : t.buyer.sellersTitle}</h2>
        {q.trim() ? <GlobalResults q={q.trim()} /> : home.sellers.length ? (
          <ul data-testid="sellers-near-you-list" className="grid gap-3 sm:grid-cols-2">
            {home.sellers.map((s) => <SellerCard key={s.seller_id} s={s} />)}
          </ul>
        ) : (
          <EmptyState testId="empty-sellers-near-you-section" icon={Store} title={t.buyer.sellersEmpty} body={t.buyer.sellersEmptyBody} />
        )}
      </section>
    </main>
  );
}
