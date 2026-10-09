import { useState } from "react";
import { toast } from "sonner";
import { api, apiError, GSTIN_RE, PINCODE_RE } from "@/lib/api";
import { usePincodes } from "@/hooks/usePincodes";
import { PincodeChips } from "@/components/PincodeChips";
import { ImageUploader } from "@/components/ImageUploader";
import { AppHeader } from "@/components/AppHeader";
import { useAuth } from "@/context/AuthContext";
import { t } from "@/translations/strings";

const P = t.profile;

export const Field = ({ label, children, hint }) => (
  <label className="block space-y-1.5">
    <span className="text-sm font-medium text-[var(--pd-text2)]">{label}</span>{children}
    {hint && <span className="block text-xs text-[var(--pd-muted)]">{hint}</span>}
  </label>
);

function validate(f) {
  if (f.shop_name.trim().length < 2) return P.errShopName;
  if (f.owner_name.trim().length < 2) return P.errOwner;
  if (f.shop_address.trim().length < 5) return P.errAddress;
  if (!PINCODE_RE.test(f.shop_pincode)) return P.errPincode;
  if (!f.category) return P.errCategory;
  if (f.gstin && !GSTIN_RE.test(f.gstin)) return P.errGstin;
  if (!f.opening_time || !f.closing_time) return P.errHours;
  if (!f.serviceable_pincodes.length) return P.errPins;
  return null;
}

export const SellerProfileForm = ({ initial, onSaved, onCancel }) => {
  const { user } = useAuth();
  const pincodes = usePincodes();
  const [f, setF] = useState({
    shop_name: "", owner_name: user.name, shop_address: "", shop_pincode: "", category: "", gstin: "",
    opening_time: "08:00", closing_time: "21:00", shop_photo: null, serviceable_pincodes: user.pincodes || [], ...initial, gstin: initial?.gstin || "",
  });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k, fn = (v) => v) => (e) => setF({ ...f, [k]: fn(e.target.value) });
  const toggle = (p) => setF({ ...f, serviceable_pincodes: f.serviceable_pincodes.includes(p) ? f.serviceable_pincodes.filter((x) => x !== p) : [...f.serviceable_pincodes, p] });

  const submit = async (e) => {
    e.preventDefault();
    const v = validate(f);
    if (v) return setError(v);
    setError(""); setBusy(true);
    try {
      const { shop_name, owner_name, shop_address, shop_pincode, category, gstin, opening_time, closing_time, shop_photo, serviceable_pincodes } = f;
      await api.put("/seller/profile", { shop_name, owner_name, shop_address, shop_pincode, category, gstin: gstin || null, opening_time, closing_time, shop_photo, serviceable_pincodes });
      toast.success(P.submitted);
      onSaved();
    } catch (err) { setError(apiError(err)); } finally { setBusy(false); }
  };

  return (
    <div className="min-h-screen">
      <AppHeader />
      <main className="mx-auto max-w-2xl px-4 py-6">
        <form data-testid="seller-profile-form" onSubmit={submit} noValidate className="space-y-5 pd-rise">
          <div>
            <h1 className="font-heading text-2xl sm:text-3xl font-bold">{initial ? P.resubmitTitle : P.title}</h1>
            <p className="text-sm text-[var(--pd-text2)] mt-1">{P.intro}</p>
          </div>
          <div className="pd-card space-y-4">
            <Field label={P.shopName}><input data-testid="profile-shop-name" className="pd-input" value={f.shop_name} onChange={set("shop_name")} placeholder={P.shopNamePh} /></Field>
            <Field label={P.ownerName}><input data-testid="profile-owner-name" className="pd-input" value={f.owner_name} onChange={set("owner_name")} /></Field>
            <Field label={P.address}><textarea data-testid="profile-shop-address" rows={2} className="pd-input h-auto py-3" value={f.shop_address} onChange={set("shop_address")} placeholder={P.addressPh} /></Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label={P.shopPincode}><input data-testid="profile-shop-pincode" inputMode="numeric" maxLength={6} className="pd-input font-mono" value={f.shop_pincode} onChange={set("shop_pincode", (v) => v.replace(/\D/g, ""))} placeholder={P.shopPincodePh} /></Field>
              <Field label={P.category}>
                <select data-testid="profile-category" className="pd-input" value={f.category} onChange={set("category")}>
                  <option value="">{P.choose}</option>
                  {t.categories.map((c) => <option key={c} value={c}>{c}</option>)}
                </select>
              </Field>
            </div>
            <Field label={P.gstin}><input data-testid="profile-gstin" maxLength={15} className="pd-input font-mono uppercase" value={f.gstin} onChange={set("gstin", (v) => v.toUpperCase().replace(/\s/g, ""))} placeholder={P.gstinPh} /></Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label={P.opening}><input data-testid="profile-opening-time" type="time" className="pd-input" value={f.opening_time} onChange={set("opening_time")} /></Field>
              <Field label={P.closing}><input data-testid="profile-closing-time" type="time" className="pd-input" value={f.closing_time} onChange={set("closing_time")} /></Field>
            </div>
            <Field label={P.photo}>
              <ImageUploader testId="profile-shop-photo" max={1} value={f.shop_photo ? [f.shop_photo] : []} onChange={(ids) => setF({ ...f, shop_photo: ids[0] || null })} />
            </Field>
          </div>
          <div className="pd-card space-y-2">
            <p className="text-sm font-medium text-[var(--pd-text2)]">{P.serviceable}</p>
            <PincodeChips testId="profile-serviceable-pincodes" pincodes={pincodes} selected={f.serviceable_pincodes} onToggle={toggle} />
            <p className="text-xs text-[var(--pd-muted)]">{P.serviceableHint}</p>
          </div>
          {error && <p data-testid="profile-error-message" role="alert" className="text-sm rounded-xl bg-[#FEF2F2] text-[#991B1B] border border-[#FECACA] px-3 py-2">{error}</p>}
          <div className="flex gap-3">
            {onCancel && <button type="button" data-testid="profile-cancel-btn" onClick={onCancel} className="h-12 px-5 rounded-xl border border-[var(--pd-border)] bg-white font-medium">{P.cancel}</button>}
            <button data-testid="profile-submit-btn" disabled={busy} className="pd-btn flex-1">{busy ? t.auth.working : P.submit}</button>
          </div>
        </form>
      </main>
    </div>
  );
};
