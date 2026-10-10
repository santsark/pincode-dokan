import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { toast } from "sonner";
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription,
  AlertDialogFooter, AlertDialogHeader, AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { api, apiError } from "@/lib/api";
import { fmt, t } from "@/translations/strings";

const CartContext = createContext(null);

export function CartProvider({ children }) {
  const [cart, setCart] = useState(null);
  const [conflict, setConflict] = useState(null);

  const refresh = useCallback(() => api.get("/buyer/cart").then((r) => setCart(r.data)).catch(() => {}), []);
  useEffect(() => { refresh(); }, [refresh]);

  const add = async (product, replace = false) => {
    try {
      const { data } = await api.post("/buyer/cart/items", { product_id: product.id, quantity: 1, replace_cart: replace });
      setCart(data);
      toast.success(t.buyer.added);
    } catch (e) {
      const d = e.response?.data?.detail;
      if (e.response?.status === 409 && d?.code === "different_seller") setConflict({ product, shop: d.shop_name });
      else toast.error(apiError(e));
    }
  };

  const setQty = async (productId, quantity) => {
    try { const { data } = await api.put(`/buyer/cart/items/${productId}`, { quantity }); setCart(data); }
    catch (e) { toast.error(apiError(e)); }
  };

  const qtyOf = (id) => cart?.items.find((i) => i.product_id === id)?.quantity || 0;

  return (
    <CartContext.Provider value={{ cart, setCart, refresh, add, setQty, qtyOf }}>
      {children}
      <AlertDialog open={!!conflict} onOpenChange={(o) => !o && setConflict(null)}>
        <AlertDialogContent data-testid="clear-cart-dialog" className="rounded-2xl w-[calc(100vw-2rem)] max-w-md">
          <AlertDialogHeader>
            <AlertDialogTitle className="font-heading">{t.cart.clearTitle}</AlertDialogTitle>
            <AlertDialogDescription data-testid="clear-cart-dialog-text">{fmt(t.cart.clearBody, { shop: conflict?.shop })}</AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter className="gap-2">
            <AlertDialogCancel data-testid="clear-cart-cancel">{t.cart.keep}</AlertDialogCancel>
            <AlertDialogAction data-testid="clear-cart-confirm" className="bg-[var(--pd-brand)] hover:bg-[var(--pd-brand-hover)]"
              onClick={() => { const p = conflict.product; setConflict(null); add(p, true); }}>
              {t.cart.clearConfirm}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </CartContext.Provider>
  );
}

export const useCart = () => useContext(CartContext);
