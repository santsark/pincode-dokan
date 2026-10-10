import { useState } from "react";
import { toast } from "sonner";
import { api, apiError, MOBILE_RE, PINCODE_RE } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { Field } from "@/components/seller/SellerProfileForm";
import { t } from "@/translations/strings";

const A = t.address;

function validate(f) {
  if (f.name.trim().length < 2) return A.errName;
  if (!MOBILE_RE.test(f.phone)) return A.errPhone;
  if (f.line1.trim().length < 3) return A.errLine1;
  if (!PINCODE_RE.test(f.pincode)) return A.errPincode;
  return null;
}

export const AddressForm = ({ onSaved, onCancel }) => {
  const { user } = useAuth();
  const [f, setF] = useState({ name: user.name, phone: user.mobile, line1: "", line2: "", landmark: "", pincode: user.selected_pincode || "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k, fn = (v) => v) => (e) => setF({ ...f, [k]: fn(e.target.value) });
  const digits = (n) => (v) => v.replace(/\D/g, "").slice(0, n);

  const submit = async (e) => {
    e.preventDefault();
    const v = validate(f);
    if (v) return setError(v);
    setBusy(true); setError("");
    try { const { data } = await api.post("/buyer/addresses", f); toast.success(A.saved); onSaved(data); }
    catch (err) { setError(apiError(err)); } finally { setBusy(false); }
  };

  return (
    <form data-testid="address-form" onSubmit={submit} noValidate className="space-y-3 rounded-2xl border border-[var(--pd-border)] bg-[var(--pd-subtle)]/50 p-3">
      <div className="grid grid-cols-2 gap-3">
        <Field label={A.name}><input data-testid="address-name-input" className="pd-input" value={f.name} onChange={set("name")} /></Field>
        <Field label={A.phone}><input data-testid="address-phone-input" inputMode="numeric" className="pd-input font-mono" value={f.phone} onChange={set("phone", digits(10))} /></Field>
      </div>
      <Field label={A.line1}><input data-testid="address-line1-input" className="pd-input" value={f.line1} onChange={set("line1")} placeholder={A.line1Ph} /></Field>
      <Field label={A.line2}><input data-testid="address-line2-input" className="pd-input" value={f.line2} onChange={set("line2")} /></Field>
      <div className="grid grid-cols-2 gap-3">
        <Field label={A.landmark}><input data-testid="address-landmark-input" className="pd-input" value={f.landmark} onChange={set("landmark")} /></Field>
        <Field label={A.pincode}><input data-testid="address-pincode-input" inputMode="numeric" className="pd-input font-mono" value={f.pincode} onChange={set("pincode", digits(6))} /></Field>
      </div>
      {error && <p data-testid="address-form-error" role="alert" className="text-sm text-[#991B1B]">{error}</p>}
      <div className="flex gap-2">
        <button type="button" data-testid="address-cancel-btn" onClick={onCancel} className="h-11 px-4 rounded-xl border border-[var(--pd-border)] bg-white">{A.cancel}</button>
        <button data-testid="address-save-btn" disabled={busy} className="pd-btn flex-1 h-11">{busy ? t.auth.working : A.save}</button>
      </div>
    </form>
  );
};
