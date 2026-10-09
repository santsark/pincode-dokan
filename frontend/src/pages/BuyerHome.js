import { useEffect, useState } from "react";
import { MapPin, Store } from "lucide-react";
import { toast } from "sonner";
import { api, apiError, fileUrl, formatINR, PINCODE_RE } from "@/lib/api";
import { usePincodes } from "@/hooks/usePincodes";
import { AppHeader } from "@/components/AppHeader";
import { StatusBanner } from "@/components/StatusBanner";
import { EmptyState } from "@/components/EmptyState";
import { PincodeChips } from "@/components/PincodeChips";
import { useAuth } from "@/context/AuthContext";
import { t } from "@/translations/strings";

export default function BuyerHome() {
  const { user } = useAuth();
  const pincodes = usePincodes();
  const [home, setHome] = useState(null);
  const [value, setValue] = useState("");
  const [error, setError] = useState("");

  useEffect(() => { api.get("/buyer/home").then((r) => setHome(r.data)).catch((e) => setError(apiError(e))); }, []);

  const save = async (code) => {
    if (!PINCODE_RE.test(code)) return setError(t.buyer.errFormat);
    setError("");
    try {
      const { data } = await api.put("/buyer/pincode", { pincode: code });
      setHome(data); setValue(""); toast.success(t.buyer.saved);
    } catch (e) { setError(apiError(e)); }
  };

  const area = pincodes.find((p) => p.pincode === home?.selected_pincode);
  return (
    <div className="min-h-screen">
      <AppHeader />
      <main className="mx-auto max-w-5xl px-4 py-6 space-y-6">
        <StatusBanner status={user.status === "suspended" ? "suspended" : null} testId="buyer-account-status-banner" />
        <section data-testid="buyer-pincode-selector" className="pd-card pd-rise space-y-4">
          <div className="flex items-start gap-3">
            <span className="h-10 w-10 shrink-0 grid place-items-center rounded-xl bg-[#FFF4ED] text-[var(--pd-brand)]"><MapPin size={20} /></span>
            <div className="min-w-0">
              <p className="text-xs uppercase tracking-wider text-[var(--pd-muted)]">{t.buyer.deliverTo}</p>
              <p data-testid="buyer-active-pincode-text" className="font-heading text-xl font-semibold truncate">
                {home?.selected_pincode ? `${home.selected_pincode}${area ? ` · ${area.area_name}` : ""}` : t.buyer.choose}
              </p>
              {home?.delivery_fee != null && (
                <p data-testid="buyer-delivery-fee" className="text-sm text-[var(--pd-text2)]">
                  {t.buyer.deliveryFee}: <span className="font-semibold text-[var(--pd-brand)]">{formatINR(home.delivery_fee)}</span>
                </p>
              )}
            </div>
          </div>
          <form onSubmit={(e) => { e.preventDefault(); save(value.trim()); }} className="flex gap-2">
            <input data-testid="buyer-pincode-input" inputMode="numeric" maxLength={6} value={value}
              onChange={(e) => setValue(e.target.value.replace(/\D/g, ""))} placeholder={t.buyer.inputPh} className="pd-input font-mono" />
            <button data-testid="btn-change-pincode" className="pd-btn px-5 shrink-0">{t.buyer.check}</button>
          </form>
          {error && <p data-testid="buyer-pincode-error" role="alert" className="text-sm text-[#991B1B]">{error}</p>}
          <div className="space-y-2">
            <p className="text-xs font-medium text-[var(--pd-muted)]">{t.buyer.serviceable}</p>
            <PincodeChips testId="buyer-pincode-chips" pincodes={pincodes} selected={[home?.selected_pincode]} onToggle={save} />
          </div>
        </section>
        <section className="space-y-3">
          <h2 className="font-heading text-lg font-semibold">{t.buyer.sellersTitle}</h2>
          {home?.sellers?.length ? (
            <ul data-testid="sellers-near-you-list" className="grid gap-3 sm:grid-cols-2">
              {home.sellers.map((s) => (
                <li key={s.seller_id} data-testid={`seller-card-${s.seller_id}`} className="pd-card flex items-center gap-3">
                  <div className="h-14 w-14 shrink-0 rounded-xl overflow-hidden bg-[var(--pd-subtle)] grid place-items-center text-[var(--pd-brand)]">
                    {s.shop_photo ? <img src={fileUrl(s.shop_photo)} alt="" className="h-full w-full object-cover" /> : <Store size={22} />}
                  </div>
                  <div className="min-w-0">
                    <p className="font-heading font-semibold truncate">{s.shop_name}</p>
                    <p className="text-xs text-[var(--pd-muted)] truncate">{s.category} · {t.buyer.hours} {s.opening_time}–{s.closing_time} · {s.product_count} {t.buyer.products}</p>
                  </div>
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState testId="empty-sellers-near-you-section" icon={Store} title={t.buyer.sellersEmpty}
              body={home?.selected_pincode ? t.buyer.sellersEmptyBody : t.buyer.pickFirst} />
          )}
        </section>
      </main>
    </div>
  );
}
