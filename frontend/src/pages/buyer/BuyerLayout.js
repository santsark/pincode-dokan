import { NavLink, Outlet } from "react-router-dom";
import { Home, ShoppingCart, Receipt } from "lucide-react";
import { AppHeader } from "@/components/AppHeader";
import { CartProvider, useCart } from "@/context/CartContext";
import { t } from "@/translations/strings";

const NAV = [["/buyer", "home", Home, true], ["/buyer/cart", "cart", ShoppingCart], ["/buyer/orders", "orders", Receipt]];

const BottomNav = () => {
  const { cart } = useCart();
  const count = cart?.item_count || 0;
  return (
    <nav data-testid="buyer-bottom-nav" className="fixed bottom-0 inset-x-0 z-30 bg-white/95 backdrop-blur border-t border-[var(--pd-border)] md:static md:bg-transparent md:border-t-0 md:border-b">
      <div className="mx-auto max-w-5xl grid grid-cols-3 md:flex md:gap-2 md:px-4">
        {NAV.map(([to, key, Icon, end]) => (
          <NavLink key={key} to={to} end={end} data-testid={`buyer-nav-${key}`}
            className={({ isActive }) => `relative flex flex-col md:flex-row items-center justify-center gap-1 md:gap-2 h-16 md:h-12 md:px-4 text-xs md:text-sm font-medium transition-colors ${
              isActive ? "text-[var(--pd-brand)]" : "text-[var(--pd-muted)] hover:text-[var(--pd-text)]"}`}>
            <span className="relative">
              <Icon size={20} />
              {key === "cart" && count > 0 && (
                <span data-testid="buyer-cart-count" className="absolute -top-2 -right-3 min-w-[18px] h-[18px] px-1 rounded-full bg-[var(--pd-brand)] text-white text-[10px] font-bold grid place-items-center">{count}</span>
              )}
            </span>
            {t.nav[key]}
          </NavLink>
        ))}
      </div>
    </nav>
  );
};

export default function BuyerLayout() {
  return (
    <CartProvider>
      <div className="min-h-screen pb-20 md:pb-0">
        <AppHeader />
        <BottomNav />
        <Outlet />
      </div>
    </CartProvider>
  );
}
