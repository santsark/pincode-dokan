import { useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Search, Star, Store } from "lucide-react";
import { useApi } from "@/hooks/useApi";
import { EmptyState } from "@/components/EmptyState";
import { FullLoader } from "@/components/ProtectedRoute";
import { OpenBadge, ShopThumb } from "@/components/buyer/SellerCard";
import { ProductCard } from "@/components/buyer/ProductCard";
import { t } from "@/translations/strings";

export default function SellerPage() {
  const { sellerId } = useParams();
  const { data: shop, error } = useApi(`/buyer/sellers/${sellerId}`);
  const { data: products } = useApi(`/buyer/sellers/${sellerId}/products`);
  const [q, setQ] = useState("");
  const [cat, setCat] = useState("");

  const cats = useMemo(() => [...new Set((products || []).map((p) => p.category))], [products]);
  const shown = (products || []).filter((p) => (!cat || p.category === cat) && p.name.toLowerCase().includes(q.trim().toLowerCase()));

  const back = <Link to="/buyer" data-testid="shop-back-link" className="inline-flex items-center gap-1 text-sm font-semibold text-[var(--pd-brand)]"><ArrowLeft size={16} />{t.buyer.backHome}</Link>;
  if (error) return <main className="mx-auto max-w-5xl px-4 py-6 space-y-4">{back}<EmptyState testId="shop-unavailable" icon={Store} title={t.buyer.shopUnavailable} body={error} /></main>;
  if (!shop || !products) return <FullLoader />;

  return (
    <main className="mx-auto max-w-5xl px-4 py-6 space-y-5">
      {back}
      <section data-testid="shop-header" className="pd-card flex items-center gap-4">
        <ShopThumb photo={shop.shop_photo} size="h-20 w-20" />
        <div className="min-w-0 space-y-1">
          <h1 data-testid="shop-name" className="font-heading text-2xl font-bold truncate">{shop.shop_name}</h1>
          <p className="text-sm text-[var(--pd-muted)]">{shop.category} · {shop.opening_time}–{shop.closing_time}</p>
          <div className="flex items-center gap-2">
            <OpenBadge open={shop.is_open} testId="shop-open-badge" />
            <span className="inline-flex items-center gap-1 text-xs text-[var(--pd-muted)]"><Star size={12} className="text-[#D97706]" />{shop.rating ?? t.buyer.ratingNew}</span>
          </div>
        </div>
      </section>
      <div className="relative">
        <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-[var(--pd-muted)]" />
        <input data-testid="shop-search-input" className="pd-input pl-9" value={q} onChange={(e) => setQ(e.target.value)} placeholder={t.buyer.shopSearchPh} />
      </div>
      <div data-testid="shop-category-filter" className="flex gap-2 overflow-x-auto pb-1 -mx-4 px-4">
        {["", ...cats].map((c) => (
          <button key={c || "all"} data-testid={`shop-category-${c || "all"}`} onClick={() => setCat(c)}
            className={`shrink-0 px-3 h-9 rounded-full text-sm font-medium border transition-colors ${cat === c ? "bg-[var(--pd-brand)] text-white border-[var(--pd-brand)]" : "bg-white border-[var(--pd-border)] text-[var(--pd-text2)]"}`}>
            {c || t.buyer.allCategories}
          </button>
        ))}
      </div>
      {shown.length ? (
        <ul data-testid="shop-product-list" className="grid gap-3 sm:grid-cols-2">{shown.map((p) => <ProductCard key={p.id} p={p} />)}</ul>
      ) : (
        <p data-testid="shop-products-empty" className="text-sm text-[var(--pd-muted)]">{t.buyer.noProducts}</p>
      )}
    </main>
  );
}
