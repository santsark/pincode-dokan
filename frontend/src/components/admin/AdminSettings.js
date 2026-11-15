import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Switch } from "@/components/ui/switch";
import { api, apiError } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import { t } from "@/translations/strings";

const X = t.admin.ops;
const FIELDS = [["platform_commission_percent", X.commission], ["default_delivery_fee", X.defaultFee], ["order_accept_timeout_minutes", X.timeout],
  ["sla_accept_minutes", X.slaAccept], ["sla_assign_minutes", X.slaAssign], ["sla_delivery_minutes", X.slaDeliver], ["max_active_jobs", X.maxJobs]];

const PincodeRow = ({ p, fee, onSaved }) => {
  const [v, setV] = useState(String(fee ?? ""));
  const saveFee = async () => { try { await api.put(`/admin/delivery-fees/${p.pincode}`, { fee: Number(v) }); toast.success(X.saved); onSaved(); } catch (e) { toast.error(apiError(e)); } };
  const toggle = async (is_active) => { try { await api.patch(`/admin/pincodes/${p.pincode}`, { is_active }); onSaved(); } catch (e) { toast.error(apiError(e)); } };
  return (
    <li data-testid={`pincode-row-${p.pincode}`} className="flex items-center gap-2 py-2">
      <div className="min-w-0 flex-1"><p className="font-mono font-semibold text-sm">{p.pincode}</p><p className="text-xs text-[var(--pd-muted)] truncate">{p.area_name}, {p.city}</p></div>
      <span className="text-sm">₹</span>
      <input data-testid={`fee-input-${p.pincode}`} type="number" min="0" className="pd-input h-9 w-20 px-2 text-sm" value={v} onChange={(e) => setV(e.target.value)} />
      <button data-testid={`fee-save-${p.pincode}`} disabled={v === String(fee)} onClick={saveFee} className="h-9 px-3 rounded-lg bg-[var(--pd-brand)] text-white text-xs font-semibold disabled:opacity-40">{X.save.split(" ")[0]}</button>
      <Switch data-testid={`pincode-active-${p.pincode}`} checked={p.is_active} onCheckedChange={toggle} aria-label={X.active} />
    </li>
  );
};

export const AdminSettings = () => {
  const { data: s, reload } = useApi("/admin/settings");
  const { data: pins, reload: reloadPins } = useApi("/admin/pincodes");
  const [f, setF] = useState(null);
  const [np, setNp] = useState({ pincode: "", area_name: "", city: "Kolkata", state: "West Bengal" });
  useEffect(() => { if (s) setF(Object.fromEntries(FIELDS.map(([k]) => [k, String(s[k] ?? "")]))); }, [s]);
  if (!s || !f || !pins) return null;

  const save = async () => {
    try { await api.patch("/admin/settings", Object.fromEntries(Object.entries(f).map(([k, v]) => [k, Number(v)]))); toast.success(X.saved); reload(); }
    catch (e) { toast.error(apiError(e)); }
  };
  const addPin = async (e) => {
    e.preventDefault();
    try { await api.post("/admin/pincodes", np); setNp({ ...np, pincode: "", area_name: "" }); reloadPins(); reload(); }
    catch (err) { toast.error(apiError(err)); }
  };

  return (
    <div className="space-y-5 max-w-3xl">
      <section data-testid="settings-form" className="pd-card space-y-3">
        <p className="font-heading font-semibold">{X.settings}</p>
        <div className="grid sm:grid-cols-2 gap-3">
          {FIELDS.map(([k, label]) => (
            <label key={k} className="block space-y-1"><span className="text-xs font-medium text-[var(--pd-text2)]">{label}</span>
              <input data-testid={`setting-${k}`} type="number" min="0" className="pd-input h-10" value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })} /></label>
          ))}
        </div>
        <button data-testid="btn-save-settings" onClick={save} className="pd-btn h-11 px-5">{X.save}</button>
      </section>
      <section className="pd-card space-y-2">
        <p className="font-heading font-semibold">{X.fees} · {X.pincodes}</p>
        <ul data-testid="pincode-settings-list" className="divide-y divide-[var(--pd-border)]">
          {pins.map((p) => <PincodeRow key={`${p.pincode}-${s.delivery_fees[p.pincode]}-${p.is_active}`} p={p} fee={s.delivery_fees[p.pincode]} onSaved={() => { reload(); reloadPins(); }} />)}
        </ul>
        <form onSubmit={addPin} className="grid grid-cols-2 sm:grid-cols-5 gap-2 pt-2">
          <input data-testid="new-pincode-input" inputMode="numeric" maxLength={6} className="pd-input h-10 text-sm font-mono" placeholder={X.pincode} value={np.pincode} onChange={(e) => setNp({ ...np, pincode: e.target.value.replace(/\D/g, "") })} />
          <input data-testid="new-pincode-area" className="pd-input h-10 text-sm" placeholder={X.area} value={np.area_name} onChange={(e) => setNp({ ...np, area_name: e.target.value })} />
          <input data-testid="new-pincode-city" className="pd-input h-10 text-sm" placeholder={X.city} value={np.city} onChange={(e) => setNp({ ...np, city: e.target.value })} />
          <input data-testid="new-pincode-state" className="pd-input h-10 text-sm" placeholder={X.state} value={np.state} onChange={(e) => setNp({ ...np, state: e.target.value })} />
          <button data-testid="btn-add-pincode" className="pd-btn h-10 text-sm">{X.addPincode}</button>
        </form>
      </section>
    </div>
  );
};
