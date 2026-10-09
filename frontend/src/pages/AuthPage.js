import { useState } from "react";
import { Navigate, useLocation, useNavigate, Link } from "react-router-dom";
import { ShoppingBasket, Store, Bike, Store as Logo } from "lucide-react";
import { api, apiError, MOBILE_RE } from "@/lib/api";
import { useAuth, ROLE_HOME } from "@/context/AuthContext";
import { usePincodes } from "@/hooks/usePincodes";
import { PincodeChips } from "@/components/PincodeChips";
import { FullLoader } from "@/components/ProtectedRoute";
import { t } from "@/translations/strings";

const ROLE_OPTS = [["buyer", ShoppingBasket], ["seller", Store], ["delivery_partner", Bike]];
const ROLE_TESTID = { buyer: "role-radio-buyer", seller: "role-radio-seller", delivery_partner: "role-radio-delivery" };

const Field = ({ label, children }) => (
  <label className="block space-y-1.5"><span className="text-sm font-medium text-[var(--pd-text2)]">{label}</span>{children}</label>
);

function validate(mode, f) {
  if (mode === "signup" && f.name.trim().length < 2) return t.auth.errName;
  if (!MOBILE_RE.test(f.mobile)) return t.auth.errMobile;
  if (mode === "signup" && f.password.length < 6) return t.auth.errPassword;
  if (mode === "signup" && f.email && !/^\S+@\S+\.\S+$/.test(f.email)) return t.auth.errEmail;
  return null;
}

export default function AuthPage() {
  const mode = useLocation().pathname === "/signup" ? "signup" : "login";
  const { user, signIn } = useAuth();
  const navigate = useNavigate();
  const pincodes = usePincodes();
  const [f, setF] = useState({ name: "", mobile: "", password: "", email: "", role: "buyer", pincodes: [] });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  if (user === null) return <FullLoader />;
  if (user) return <Navigate to={ROLE_HOME[user.role]} replace />;

  const set = (k) => (e) => setF({ ...f, [k]: k === "mobile" ? e.target.value.replace(/\D/g, "").slice(0, 10) : e.target.value });
  const togglePin = (p) => setF({ ...f, pincodes: f.pincodes.includes(p) ? f.pincodes.filter((x) => x !== p) : [...f.pincodes, p] });

  const submit = async (e) => {
    e.preventDefault();
    const v = validate(mode, f);
    if (v) return setError(v);
    setError(""); setBusy(true);
    try {
      const body = mode === "login" ? { mobile: f.mobile, password: f.password }
        : { ...f, email: f.email || null, pincodes: f.role === "buyer" ? [] : f.pincodes };
      const { data } = await api.post(mode === "login" ? "/auth/login" : "/auth/register", body);
      navigate(ROLE_HOME[signIn(data).role], { replace: true });
    } catch (err) {
      setError(apiError(err));
    } finally { setBusy(false); }
  };

  const input = "pd-input";
  return (
    <div className="min-h-screen md:grid md:grid-cols-2">
      <aside className="relative hidden md:block bg-cover bg-center"
        style={{ backgroundImage: "url(https://images.unsplash.com/photo-1542838132-92c53300491e?auto=format&fit=crop&w=1200&q=70)" }}>
        <div className="absolute inset-0 bg-[#1C1917]/55" />
        <div className="relative h-full flex flex-col justify-end p-12 text-white">
          <p className="font-heading text-5xl font-bold leading-tight">{t.app.name}</p>
          <p className="mt-3 text-lg opacity-90">{t.app.tagline}</p>
        </div>
      </aside>
      <main className="flex items-start md:items-center justify-center px-4 py-8">
        <div data-testid="auth-container-card" className="w-full max-w-md pd-rise">
          <div className="flex items-center gap-2 mb-8 md:hidden">
            <span className="h-9 w-9 grid place-items-center rounded-xl bg-[var(--pd-brand)] text-white"><Logo size={18} /></span>
            <div><p className="font-heading font-bold text-lg leading-none">{t.app.name}</p>
              <p className="text-xs text-[var(--pd-muted)] mt-1">{t.app.tagline}</p></div>
          </div>
          <h1 className="font-heading text-3xl font-bold">{mode === "login" ? t.auth.welcome : t.auth.create}</h1>
          <div className="mt-5 grid grid-cols-2 p-1 rounded-xl bg-[var(--pd-subtle)] border border-[var(--pd-border)]">
            {[["login", t.auth.login, "tab-auth-login"], ["signup", t.auth.signup, "tab-auth-signup"]].map(([m, label, id]) => (
              <Link key={m} to={`/${m}`} data-testid={id} onClick={() => setError("")}
                className={`text-center py-2 rounded-lg text-sm font-semibold transition-colors ${mode === m ? "bg-white shadow-sm text-[var(--pd-text)]" : "text-[var(--pd-muted)]"}`}>
                {label}
              </Link>
            ))}
          </div>

          <form onSubmit={submit} noValidate className="mt-6 space-y-4">
            {mode === "signup" && (
              <Field label={t.auth.role}>
                <div className="grid grid-cols-3 gap-2">
                  {ROLE_OPTS.map(([r, Icon]) => (
                    <button type="button" key={r} data-testid={ROLE_TESTID[r]} onClick={() => setF({ ...f, role: r })}
                      aria-pressed={f.role === r}
                      className={`flex flex-col items-center gap-1 rounded-xl border p-3 text-xs font-semibold transition-colors ${
                        f.role === r ? "border-[var(--pd-brand)] bg-[#FFF4ED] text-[var(--pd-brand)]" : "border-[var(--pd-border)] bg-white text-[var(--pd-text2)]"}`}>
                      <Icon size={20} />{t.roles[r]}
                    </button>
                  ))}
                </div>
                <p className="text-xs text-[var(--pd-muted)]">{t.roleHints[f.role]}</p>
              </Field>
            )}
            {mode === "signup" && (
              <Field label={t.auth.name}>
                <input data-testid="input-full-name" className={input} value={f.name} onChange={set("name")} placeholder={t.auth.namePh} />
              </Field>
            )}
            <Field label={t.auth.mobile}>
              <div className="flex">
                <span className="px-3 grid place-items-center rounded-l-xl border border-r-0 border-[var(--pd-border)] bg-[var(--pd-subtle)] text-sm font-mono">+91</span>
                <input data-testid="input-mobile-number" inputMode="numeric" className={`${input} rounded-l-none font-mono`}
                  value={f.mobile} onChange={set("mobile")} placeholder={t.auth.mobilePh} />
              </div>
            </Field>
            <Field label={t.auth.password}>
              <input data-testid="input-password" type="password" className={input} value={f.password} onChange={set("password")} placeholder={t.auth.passwordPh} />
            </Field>
            {mode === "signup" && (
              <Field label={t.auth.email}>
                <input data-testid="input-email-optional" type="email" className={input} value={f.email} onChange={set("email")} placeholder={t.auth.emailPh} />
              </Field>
            )}
            {mode === "signup" && f.role !== "buyer" && (
              <Field label={t.auth.pincodes}>
                <PincodeChips testId="signup-pincodes-multiselect" pincodes={pincodes} selected={f.pincodes} onToggle={togglePin} />
                <p className="text-xs text-[var(--pd-muted)]">{t.auth.pincodesHint}</p>
              </Field>
            )}
            {error && <p data-testid="auth-error-message" role="alert" className="text-sm rounded-xl bg-[#FEF2F2] text-[#991B1B] border border-[#FECACA] px-3 py-2">{error}</p>}
            <button data-testid="btn-submit-auth" disabled={busy} className="pd-btn w-full h-12">
              {busy ? t.auth.working : mode === "login" ? t.auth.submitLogin : t.auth.submitSignup}
            </button>
            <p className="text-sm text-center text-[var(--pd-muted)]">
              {mode === "login" ? t.auth.noAccount : t.auth.haveAccount}{" "}
              <Link data-testid="auth-switch-link" to={mode === "login" ? "/signup" : "/login"} onClick={() => setError("")} className="font-semibold text-[var(--pd-brand)]">
                {mode === "login" ? t.auth.signup : t.auth.login}
              </Link>
            </p>
          </form>
        </div>
      </main>
    </div>
  );
}
