import { Minus, Plus, Package } from "lucide-react";
import { useCart } from "@/context/CartContext";
import { fileUrl, formatINR } from "@/lib/api";
import { t } from "@/translations/strings";

export const QtyStepper = ({ productId, qty, stock }) => {
  const { setQty } = useCart();
  return (
    <div data-testid={`qty-stepper-${productId}`} className="inline-flex items-center h-9 rounded-xl border border-[var(--pd-brand)] text-[var(--pd-brand)]">
      <button data-testid={`qty-dec-${productId}`} aria-label="-" onClick={() => setQty(productId, qty - 1)} className="h-9 w-9 grid place-items-center"><Minus size={14} /></button>
      <span data-testid={`qty-value-${productId}`} className="w-7 text-center text-sm font-semibold">{qty}</span>
      <button data-testid={`qty-inc-${productId}`} aria-label="+" disabled={qty >= stock} onClick={() => setQty(productId, qty + 1)}
        className="h-9 w-9 grid place-items-center disabled:opacity-30"><Plus size={14} /></button>
    </div>
  );
};

export const ProductCard = ({ p, shopName }) => {
  const { add, qtyOf } = useCart();
  const qty = qtyOf(p.id);
  const out = p.stock <= 0;
  return (
    <li data-testid={`buyer-product-${p.id}`} className="pd-card p-3 flex gap-3">
      <div className="h-20 w-20 shrink-0 rounded-xl overflow-hidden bg-[var(--pd-subtle)] grid place-items-center text-[var(--pd-muted)]">
        {p.photos?.[0] ? <img src={fileUrl(p.photos[0])} alt="" className="h-full w-full object-cover" /> : <Package size={22} />}
      </div>
      <div className="min-w-0 flex-1 flex flex-col">
        <p className="font-semibold truncate">{p.name}</p>
        <p className="text-xs text-[var(--pd-muted)] truncate">{p.unit}{shopName ? ` · ${shopName}` : ""}</p>
        <div className="mt-auto pt-2 flex items-end justify-between gap-2">
          <div>
            <span className="font-semibold text-[var(--pd-brand)]">{formatINR(p.price)}</span>
            {p.mrp > p.price && <span className="ml-1.5 text-xs text-[var(--pd-muted)] line-through">{formatINR(p.mrp)}</span>}
          </div>
          {out ? (
            <span data-testid={`buyer-out-of-stock-${p.id}`} className="pd-badge bg-[#FEF2F2] text-[#991B1B] border border-[#FECACA]">{t.buyer.outOfStock}</span>
          ) : qty > 0 ? (
            <QtyStepper productId={p.id} qty={qty} stock={p.stock} />
          ) : (
            <button data-testid={`add-to-cart-${p.id}`} onClick={() => add(p)} className="h-9 px-4 rounded-xl bg-[var(--pd-brand)] text-white text-sm font-semibold active:scale-95 transition-transform">{t.buyer.add}</button>
          )}
        </div>
      </div>
    </li>
  );
};
