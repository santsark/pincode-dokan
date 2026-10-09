import { useState } from "react";
import { Package, Pencil, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { Switch } from "@/components/ui/switch";
import { api, apiError, fileUrl, formatINR } from "@/lib/api";
import { t } from "@/translations/strings";

const T = t.products;

export const ProductRow = ({ p, onChange, onEdit, onDeleted }) => {
  const [stock, setStock] = useState(String(p.stock));
  const [confirm, setConfirm] = useState(false);
  const id = p.id;

  const patch = async (body, msg) => {
    try { const { data } = await api.patch(`/seller/products/${id}`, body); onChange(data); if (msg) toast.success(msg); }
    catch (e) { toast.error(apiError(e)); }
  };
  const saveStock = () => {
    const n = Number(stock);
    if (stock === "" || !Number.isInteger(n) || n < 0) return toast.error(T.errStock);
    patch({ stock: n }, T.stockSaved);
  };
  const remove = async () => {
    try { await api.delete(`/seller/products/${id}`); toast.success(T.deleted); onDeleted(id); }
    catch (e) { toast.error(apiError(e)); }
  };

  return (
    <li data-testid={`product-row-${id}`} className={`pd-card p-3 sm:p-4 flex gap-3 ${p.is_active ? "" : "opacity-70"}`}>
      <div className="h-16 w-16 shrink-0 rounded-xl overflow-hidden bg-[var(--pd-subtle)] grid place-items-center text-[var(--pd-muted)]">
        {p.photos[0] ? <img src={fileUrl(p.photos[0])} alt="" className="h-full w-full object-cover" /> : <Package size={22} />}
      </div>
      <div className="min-w-0 flex-1 space-y-2">
        <div className="flex items-start gap-2">
          <div className="min-w-0 flex-1">
            <p data-testid={`product-name-${id}`} className="font-semibold truncate">{p.name}</p>
            <p className="text-xs text-[var(--pd-muted)] truncate">{p.unit} · {p.category}</p>
          </div>
          <div className="text-right shrink-0">
            <p data-testid={`product-price-${id}`} className="font-semibold text-[var(--pd-brand)]">{formatINR(p.price)}</p>
            {p.mrp > p.price && <p className="text-xs text-[var(--pd-muted)] line-through">{T.mrp} {formatINR(p.mrp)}</p>}
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {p.stock === 0 && <span data-testid={`product-out-of-stock-${id}`} className="pd-badge bg-[#FEF2F2] text-[#991B1B] border border-[#FECACA]">{T.outOfStock}</span>}
          {!p.is_active && <span className="pd-badge bg-[var(--pd-subtle)] text-[var(--pd-muted)] border border-[var(--pd-border)]">{T.inactive}</span>}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <label className="flex items-center gap-1 text-xs text-[var(--pd-muted)]">{T.stock}
            <input data-testid={`product-stock-quick-${id}`} type="number" min="0" step="1" inputMode="numeric" value={stock}
              onChange={(e) => setStock(e.target.value)} onKeyDown={(e) => e.key === "Enter" && saveStock()}
              className="pd-input h-9 w-20 px-2 text-sm" />
          </label>
          {stock !== String(p.stock) && <button data-testid={`product-stock-save-${id}`} onClick={saveStock} className="h-9 px-3 rounded-lg bg-[var(--pd-brand)] text-white text-xs font-semibold">{T.save}</button>}
          <label className="flex items-center gap-1.5 text-xs text-[var(--pd-muted)] ml-auto">{T.active}
            <Switch data-testid={`product-active-toggle-${id}`} checked={p.is_active} onCheckedChange={(v) => patch({ is_active: v })} />
          </label>
        </div>
        <div className="flex items-center gap-2 justify-end">
          {confirm ? (
            <>
              <span className="text-xs text-[#991B1B]">{T.confirmDelete}</span>
              <button data-testid={`product-delete-confirm-${id}`} onClick={remove} className="h-8 px-3 rounded-lg bg-[#991B1B] text-white text-xs font-semibold">{T.yes}</button>
              <button data-testid={`product-delete-cancel-${id}`} onClick={() => setConfirm(false)} className="h-8 px-3 rounded-lg border border-[var(--pd-border)] text-xs">{T.no}</button>
            </>
          ) : (
            <>
              <button data-testid={`product-edit-${id}`} onClick={() => onEdit(p)} className="h-8 px-3 rounded-lg border border-[var(--pd-border)] text-xs inline-flex items-center gap-1"><Pencil size={13} />{T.edit}</button>
              <button data-testid={`product-delete-${id}`} onClick={() => setConfirm(true)} className="h-8 px-3 rounded-lg border border-[var(--pd-border)] text-xs text-[#991B1B] inline-flex items-center gap-1"><Trash2 size={13} />{T.delete}</button>
            </>
          )}
        </div>
      </div>
    </li>
  );
};
