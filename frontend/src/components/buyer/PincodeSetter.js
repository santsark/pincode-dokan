import { useState } from "react";
import { LocateFixed, Loader2 } from "lucide-react";
import { toast } from "sonner";
import { api, apiError, PINCODE_RE } from "@/lib/api";
import { usePincodes } from "@/hooks/usePincodes";
import { PincodeChips } from "@/components/PincodeChips";
import { WaitlistForm } from "@/components/buyer/WaitlistForm";
import { t } from "@/translations/strings";

export const PincodeSetter = ({ current, onSaved }) => {
  const pincodes = usePincodes();
  const [value, setValue] = useState("");
  const [error, setError] = useState("");
  const [missing, setMissing] = useState(null);
  const [locating, setLocating] = useState(false);

  const save = async (code) => {
    if (!PINCODE_RE.test(code)) return setError(t.buyer.errFormat);
    setError("");
    if (pincodes.length && !pincodes.some((p) => p.pincode === code)) return setMissing(code);
    try {
      const { data } = await api.put("/buyer/pincode", { pincode: code });
      setValue(""); setMissing(null); toast.success(t.buyer.saved); onSaved(data);
    } catch (e) { setError(apiError(e)); }
  };

  const locate = () => {
    if (!navigator.geolocation) return toast.error(t.buyer.locateFail);
    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      async ({ coords }) => {
        try {
          const { data } = await api.get("/geo/pincode", { params: { lat: coords.latitude, lon: coords.longitude } });
          setValue(data.pincode);
          await save(data.pincode);
        } catch { toast.error(t.buyer.locateFail); } finally { setLocating(false); }
      },
      () => { setLocating(false); toast.error(t.buyer.locateDenied); },
      { timeout: 10000 }
    );
  };

  if (missing) return <WaitlistForm pincode={missing} onReset={() => { setMissing(null); setValue(""); }} />;

  return (
    <div data-testid="buyer-pincode-selector" className="space-y-4">
      <form onSubmit={(e) => { e.preventDefault(); save(value.trim()); }} className="flex gap-2">
        <input data-testid="buyer-pincode-input" inputMode="numeric" maxLength={6} value={value}
          onChange={(e) => setValue(e.target.value.replace(/\D/g, ""))} placeholder={t.buyer.inputPh} className="pd-input font-mono" />
        <button data-testid="btn-change-pincode" className="pd-btn px-5 shrink-0">{t.buyer.check}</button>
      </form>
      <button type="button" data-testid="btn-use-location" onClick={locate} disabled={locating}
        className="inline-flex items-center gap-2 text-sm font-semibold text-[var(--pd-brand)] disabled:opacity-60">
        {locating ? <Loader2 size={16} className="animate-spin" /> : <LocateFixed size={16} />}
        {locating ? t.buyer.locating : t.buyer.useLocation}
      </button>
      {error && <p data-testid="buyer-pincode-error" role="alert" className="text-sm text-[#991B1B]">{error}</p>}
      <div className="space-y-2">
        <p className="text-xs font-medium text-[var(--pd-muted)]">{t.buyer.serviceable}</p>
        <PincodeChips testId="buyer-pincode-chips" pincodes={pincodes} selected={[current]} onToggle={save} />
      </div>
    </div>
  );
};
