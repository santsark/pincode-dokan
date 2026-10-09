import { LogOut, Store, Menu } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { t } from "@/translations/strings";

export const AppHeader = ({ onMenu }) => {
  const { user, logout } = useAuth();
  return (
    <header data-testid="app-navigation-bar" className="sticky top-0 z-30 bg-[var(--pd-canvas)]/90 backdrop-blur-md border-b border-[var(--pd-border)]">
      <div className="mx-auto max-w-5xl flex items-center gap-3 px-4 h-14">
        {onMenu && (
          <button data-testid="admin-sidebar-mobile-toggle" onClick={onMenu} aria-label={t.header.menu}
            className="md:hidden -ml-1 h-10 w-10 grid place-items-center rounded-xl hover:bg-[var(--pd-subtle)]">
            <Menu size={20} />
          </button>
        )}
        <div data-testid="brand-logo-parar-dokan" className="flex items-center gap-2 font-heading font-bold text-lg">
          <span className="h-8 w-8 grid place-items-center rounded-lg bg-[var(--pd-brand)] text-white"><Store size={16} /></span>
          {t.app.name}
        </div>
        <span data-testid="user-current-role-badge" className="ml-auto pd-badge bg-[var(--pd-subtle)] text-[var(--pd-text2)] border border-[var(--pd-border)]">
          {t.roles[user?.role]}
        </span>
        <button data-testid="btn-logout" onClick={logout} aria-label={t.header.logout}
          className="h-10 w-10 grid place-items-center rounded-xl hover:bg-[var(--pd-subtle)] transition-colors">
          <LogOut size={18} />
        </button>
      </div>
    </header>
  );
};
