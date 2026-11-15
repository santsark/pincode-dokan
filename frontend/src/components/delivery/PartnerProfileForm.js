import { useState } from "react";
import { toast } from "sonner";
import { Bike } from "lucide-react";
import { api, apiError } from "@/lib/api";
import { usePincodes } from "@/hooks/usePincodes";
import { PincodeChips } from "@/components/PincodeChips";
import { AppHeader } from "@/components/AppHeader";
import { Field } from "@/components/seller/SellerProfileForm";
import { useAuth } from "@/context/AuthContext";
import { t } from "@/translations/strings";

const P = t.partnerProfile;
const REG_RE = /^[A-Z]{2}[0-9]{1,2}[A-Z]{0,3}[0-9]{1,4}$/;

function validate(f) {
  if (f.full_name.trim().length < 2) return P.errName;
  if (f.vehicle_type !== "bicycle" && !REG_RE.test(f.vehicle_reg.replace(/[\s-]/g, ""))) return P.errReg;
  if (!f.serviceable_pincodes.length) return P.errPins;
  return null;
}

export const PartnerProfileForm = ({ initial, onSaved, onCancel }) => {
  const { user } = useAuth();
  const pincodes = usePincodes();
  const [f, setF] = useState({
    full_name: initial?.full_name || user.name, vehicle_type: initial?.vehicle_type || "two_wheeler",
    vehicle_reg: initial?.vehicle_reg || "", serviceable_pincodes: initial?.serviceable_pincodes || user.pincodes || [],
  });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const toggle = (p) => setF({ ...f, serviceable_pincodes: f.serviceable_pincodes.includes(p) ? f.serviceable_pincodes.filter((x) => x !== p) : [...f.serviceable_pincodes, p] });

  const submit = async (e) => {
    e.preventDefault();
    const v = validate(f);
    if (v) return setError(v);
    setError(""); setBusy(true);
    try {
      await api.put("/delivery/profile", { ...f, vehicle_reg: f.vehicle_type === "bicycle" ? null : f.vehicle_reg });
      toast.success(P.submitted); onSaved();
    } catch (err) { setError(apiError(err)); } finally { setBusy(false); }
  };

  return (
    <div className="min-h-screen">
      <AppHeader />
      <main className="mx-auto max-w-2xl px-4 py-6">
        <form data-testid="partner-profile-form" onSubmit={submit} noValidate className="space-y-5 pd-rise">
          <div>
            <h1 className="font-heading text-2xl sm:text-3xl font-bold">{initial ? P.resubmitTitle : P.title}</h1>
            <p className="text-sm text-[var(--pd-text2)] mt-1">{P.intro}</p>
          </div>
          <div className="pd-card space-y-4">
            <Field label={P.fullName}><input data-testid="partner-full-name" className="pd-input" value={f.full_name} onChange={(e) => setF({ ...f, full_name: e.target.value })} /></Field>
            <Field label={P.vehicle}>
              <div className="grid grid-cols-3 gap-2">
                {Object.entries(P.vehicles).map(([k, label]) => (
                  <button type="button" key={k} data-testid={`partner-vehicle-${k}`} aria-pressed={f.vehicle_type === k} onClick={() => setF({ ...f, vehicle_type: k })}
                    className={`flex flex-col items-center gap-1 rounded-xl border p-3 text-xs font-semibold transition-colors ${f.vehicle_type === k ? "border-[var(--pd-brand)] bg-[#FFF4ED] text-[var(--pd-brand)]" : "border-[var(--pd-border)] bg-white text-[var(--pd-text2)]"}`}>
                    <Bike size={18} />{label}
                  </button>
                ))}
              </div>
            </Field>
            {f.vehicle_type !== "bicycle" && (
              <Field label={P.reg} hint={P.regHint}>
                <input data-testid="partner-vehicle-reg" maxLength={13} className="pd-input font-mono uppercase" value={f.vehicle_reg}
                  onChange={(e) => setF({ ...f, vehicle_reg: e.target.value.toUpperCase() })} placeholder={P.regPh} />
              </Field>
            )}
          </div>
          <div className="pd-card space-y-2">
            <p className="text-sm font-medium text-[var(--pd-text2)]">{P.pincodes}</p>
            <PincodeChips testId="partner-serviceable-pincodes" pincodes={pincodes} selected={f.serviceable_pincodes} onToggle={toggle} />
            <p className="text-xs text-[var(--pd-muted)]">{P.pincodesHint}</p>
          </div>
          {error && <p data-testid="partner-profile-error" role="alert" className="text-sm rounded-xl bg-[#FEF2F2] text-[#991B1B] border border-[#FECACA] px-3 py-2">{error}</p>}
          <div className="flex gap-3">
            {onCancel && <button type="button" data-testid="partner-profile-cancel" onClick={onCancel} className="h-12 px-5 rounded-xl border border-[var(--pd-border)] bg-white font-medium">{P.cancel}</button>}
            <button data-testid="partner-profile-submit" disabled={busy} className="pd-btn flex-1">{busy ? t.auth.working : P.submit}</button>
          </div>
        </form>
      </main>
    </div>
  );
};
