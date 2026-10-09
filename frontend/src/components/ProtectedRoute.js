import { Navigate } from "react-router-dom";
import { useAuth, ROLE_HOME } from "@/context/AuthContext";
import { t } from "@/translations/strings";

export const FullLoader = () => (
  <div className="min-h-screen flex items-center justify-center text-[var(--pd-muted)]" data-testid="app-loading">
    {t.app.loading}
  </div>
);

export const ProtectedRoute = ({ role, children }) => {
  const { user } = useAuth();
  if (user === null) return <FullLoader />;
  if (!user) return <Navigate to="/login" replace />;
  if (role && user.role !== role) return <Navigate to={ROLE_HOME[user.role]} replace />;
  return children;
};

export const HomeRedirect = () => {
  const { user } = useAuth();
  if (user === null) return <FullLoader />;
  return <Navigate to={user ? ROLE_HOME[user.role] : "/login"} replace />;
};
