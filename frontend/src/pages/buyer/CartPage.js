import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ShoppingCart, Package, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { api, apiError, fileUrl, formatINR } from "@/lib/api";
import { useCart } from "@/context/CartContext";
import { EmptyState } from "@/components/EmptyState";
import { FullLoader } from "@/components/ProtectedRoute";
import { QtyStepper } from "@/components/buyer/ProductCard";
import { AddressPicker } from "@/components/buyer/AddressPicker";
import { fmt, t } from "@/translations/strings";

const C = t.cart;

export const Totals = ({ q, testPrefix = "cart" }) => (
  <dl className="space-y-2 text-sm">
    <div className="flex justify-between"><dt className="text-[var(--pd-text2)]">{C.itemTotal}</dt><dd data-testid={`${testPrefix}-item-total`}>{formatINR(q.item_total)}</dd></div>
    <div className="flex justify-between"><dt className="text-[var(--pd-text2)]">{C.deliveryFee}</dt><dd data-testid={`${testPrefix}-delivery-fee`}>{formatINR(q.delivery_fee)}</dd></div>
    <div className="flex justify-between border-t border-[var(--pd-border)] pt-2 font-heading text-lg font-semibold"><dt>{C.grandTotal}</dt><dd data-testid={`${testPrefix}-grand-total`} className="text-[var(--pd-brand)]">{formatINR(q.grand_total)}</dd></div>
  </dl>
);

const CartLine = ({ line }) => {
  const { setQty } = useCart();
  return (
    <li data-testid={`cart-line-${line.product_id}`} className="flex gap-3 py-3 first:pt-0 last:pb-0">
      <div className="h-14 w-14 shrink-0 rounded-xl overflow-hidden bg-[var(--pd-subtle)] grid place-items-center text-[var(--pd-muted)]">
        {line.photo ? <img src={fileUrl(line.photo)} alt="" className="h-full w-full object-cover" /> : <Package size={18} />}
      </div>
      <div className="min-w-0 flex-1 space-y-1">
        <div className="flex justify-between gap-2">
          <p className="font-semibold truncate">{line.name}</p>
          <p data-testid={`cart-line-total-${line.product_id}`} className="font-semibold shrink-0">{formatINR(line.line_total)}</p>
        </div>
        <p className="text-xs text-[var(--pd-muted)]">{line.unit} · {formatINR(line.unit_price)}</p>
        {line.issue && <p data-testid={`cart-line-issue-${line.product_id}`} className="text-xs text-[#991B1B]">{fmt(C[`issue_${line.issue}`], { stock: line.stock })}</p>}
        <div className="flex items-center justify-between">
          {line.issue === "unavailable" || line.issue === "out_of_stock" ? <span /> : <QtyStepper productId={line.product_id} qty={line.quantity} stock={line.stock} />}
          <button data-testid={`cart-remove-${line.product_id}`} onClick={() => setQty(line.product_id, 0)} className="inline-flex items-center gap-1 text-xs text-[var(--pd-muted)] hover:text-[#991B1B]"><Trash2 size={13} />{C.remove}</button>
        </div>
      </div>
    </li>
  );
};

export default function CartPage() {
  const { cart, refresh } = useCart();
  const navigate = useNavigate();
  const [address, setAddress] = useState(null);
  const [quote, setQuote] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => { refresh(); }, [refresh]);
  useEffect(() => {
    if (!cart) return;
    api.get("/buyer/cart", { params: { pincode: address?.pincode } }).then((r) => setQuote(r.data)).catch(() => setQuote(cart));
  }, [cart, address]);

  if (!cart || !quote) return <FullLoader />;
  if (!cart.items.length) {
    return (
      <main className="mx-auto max-w-2xl px-4 py-6 space-y-4">
        <EmptyState testId="cart-empty-state" icon={ShoppingCart} title={C.empty} body={C.emptyBody} />
        <Link to="/buyer" data-testid="cart-browse-link" className="pd-btn inline-flex items-center px-5">{C.browse}</Link>
      </main>
    );
  }

  const seller = quote.seller;
  const notServed = address && seller && !seller.serviceable_pincodes.includes(address.pincode);
  const blocker = !seller?.available ? C.sellerUnavailable : !quote.can_checkout ? C.fixCart
    : notServed ? fmt(C.notServed, { shop: seller.shop_name, pincode: address.pincode }) : !address ? C.chooseAddress : null;

  const checkout = async () => {
    setBusy(true);
    try { const { data } = await api.post("/buyer/checkout", { address_id: address.id }); navigate(`/buyer/pay/${data.payment_id}`); }
    catch (e) { toast.error(apiError(e)); } finally { setBusy(false); }
  };

  return (
    <main className="mx-auto max-w-2xl px-4 py-6 space-y-4">
      <h1 className="font-heading text-2xl sm:text-3xl font-bold">{C.title}</h1>
      <section className="pd-card space-y-3">
        <p className="text-sm text-[var(--pd-muted)]">{C.from} <Link data-testid="cart-shop-name" to={`/buyer/shop/${seller?.seller_id}`} className="font-semibold text-[var(--pd-text)]">{seller?.shop_name}</Link></p>
        <ul data-testid="cart-lines" className="divide-y divide-[var(--pd-border)]">{quote.items.map((l) => <CartLine key={l.product_id} line={l} />)}</ul>
      </section>
      <AddressPicker selectedId={address?.id} onSelect={setAddress} />
      <section className="pd-card space-y-4">
        <Totals q={quote} />
        {blocker && <p data-testid="checkout-blocker" role="alert" className="text-sm rounded-xl bg-[#FEF3C7] text-[#92400E] border border-[#FDE68A] px-3 py-2">{blocker}</p>}
        <button data-testid="btn-checkout" disabled={!!blocker || busy} onClick={checkout} className="pd-btn w-full disabled:cursor-not-allowed">
          {busy ? t.auth.working : `${C.checkout} · ${formatINR(quote.grand_total)}`}
        </button>
      </section>
    </main>
  );
}
