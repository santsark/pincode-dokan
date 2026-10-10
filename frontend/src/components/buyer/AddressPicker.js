import { useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { api, apiError } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import { AddressForm } from "@/components/buyer/AddressForm";
import { t } from "@/translations/strings";

const A = t.address;

export const AddressPicker = ({ selectedId, onSelect }) => {
  const { data: list, reload } = useApi("/buyer/addresses");
  const [adding, setAdding] = useState(false);

  const remove = async (id) => {
    try { await api.delete(`/buyer/addresses/${id}`); if (id === selectedId) onSelect(null); reload(); }
    catch (e) { toast.error(apiError(e)); }
  };

  return (
    <section data-testid="address-picker" className="pd-card space-y-3">
      <h2 className="font-heading text-lg font-semibold">{A.title}</h2>
      {list && !list.length && !adding && <p className="text-sm text-[var(--pd-muted)]">{A.none}</p>}
      <ul className="space-y-2">
        {list?.map((a) => (
          <li key={a.id}>
            <label data-testid={`address-option-${a.id}`} className={`flex items-start gap-3 rounded-xl border p-3 cursor-pointer transition-colors ${selectedId === a.id ? "border-[var(--pd-brand)] bg-[#FFF4ED]" : "border-[var(--pd-border)]"}`}>
              <input type="radio" name="address" className="mt-1 accent-[#C2410C]" checked={selectedId === a.id} onChange={() => onSelect(a)} data-testid={`address-radio-${a.id}`} />
              <div className="min-w-0 flex-1 text-sm">
                <p className="font-semibold">{a.name} · <span className="font-mono">{a.phone}</span></p>
                <p className="text-[var(--pd-text2)] break-words">{[a.line1, a.line2, a.landmark].filter(Boolean).join(", ")} – <span className="font-mono">{a.pincode}</span></p>
              </div>
              <button type="button" aria-label={A.delete} data-testid={`address-delete-${a.id}`} onClick={(e) => { e.preventDefault(); remove(a.id); }} className="text-[var(--pd-muted)] hover:text-[#991B1B]"><Trash2 size={16} /></button>
            </label>
          </li>
        ))}
      </ul>
      {adding ? (
        <AddressForm onCancel={() => setAdding(false)} onSaved={(a) => { setAdding(false); reload(); onSelect(a); }} />
      ) : (
        <button data-testid="btn-add-address" onClick={() => setAdding(true)} className="inline-flex items-center gap-1.5 text-sm font-semibold text-[var(--pd-brand)]"><Plus size={16} />{A.add}</button>
      )}
    </section>
  );
};
