import { useState } from "react";
import { toast } from "sonner";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Switch } from "@/components/ui/switch";
import { ImageUploader } from "@/components/ImageUploader";
import { Field } from "@/components/seller/SellerProfileForm";
import { api, apiError } from "@/lib/api";
import { t } from "@/translations/strings";

const T = t.products;
const EMPTY = { name: "", description: "", category: "", price: "", mrp: "", unit: "", stock: "0", photos: [], is_active: true };

function validate(f) {
  const price = Number(f.price), stock = Number(f.stock);
  if (f.name.trim().length < 2) return T.errName;
  if (!f.category) return T.errCategory;
  if (!(price > 0)) return T.errPrice;
  if (f.mrp !== "" && !(Number(f.mrp) >= price)) return T.errMrp;
  if (!f.unit.trim()) return T.errUnit;
  if (f.stock === "" || !Number.isInteger(stock) || stock < 0) return T.errStock;
  return null;
}

const toForm = (p) => (p ? { ...p, price: String(p.price), mrp: p.mrp == null ? "" : String(p.mrp), stock: String(p.stock) } : EMPTY);

export const ProductFormDialog = ({ product, open, onClose, onSaved }) => (
  <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
    <DialogContent aria-describedby={undefined} data-testid="product-form-dialog" className="max-w-lg max-h-[90vh] overflow-y-auto rounded-2xl w-[calc(100vw-2rem)]">
      <DialogHeader><DialogTitle className="font-heading">{product ? T.editTitle : T.newTitle}</DialogTitle></DialogHeader>
      {open && <ProductForm key={product?.id || "new"} product={product} onClose={onClose} onSaved={onSaved} />}
    </DialogContent>
  </Dialog>
);

const ProductForm = ({ product, onClose, onSaved }) => {
  const [f, setF] = useState(toForm(product));
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    const v = validate(f);
    if (v) return setError(v);
    setError(""); setBusy(true);
    const body = { name: f.name.trim(), description: f.description.trim(), category: f.category, price: Number(f.price),
      mrp: f.mrp === "" ? null : Number(f.mrp), unit: f.unit.trim(), stock: Number(f.stock), photos: f.photos, is_active: f.is_active };
    try {
      if (product) await api.put(`/seller/products/${product.id}`, body);
      else await api.post("/seller/products", body);
      toast.success(T.saved);
      onSaved();
    } catch (err) { setError(apiError(err)); } finally { setBusy(false); }
  };

  return (
    <form onSubmit={submit} noValidate className="space-y-4">
      <Field label={T.name}><input data-testid="product-name-input" className="pd-input" value={f.name} onChange={set("name")} placeholder={T.namePh} /></Field>
      <Field label={T.description}><textarea data-testid="product-description-input" rows={2} className="pd-input h-auto py-3" value={f.description} onChange={set("description")} /></Field>
      <div className="grid grid-cols-2 gap-3">
        <Field label={T.category}>
          <select data-testid="product-category-select" className="pd-input" value={f.category} onChange={set("category")}>
            <option value="">{t.profile.choose}</option>
            {t.categories.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
        </Field>
        <Field label={T.unit}><input data-testid="product-unit-input" className="pd-input" value={f.unit} onChange={set("unit")} placeholder={T.unitPh} /></Field>
        <Field label={T.price}><input data-testid="product-price-input" type="number" inputMode="decimal" min="0" step="0.01" className="pd-input" value={f.price} onChange={set("price")} /></Field>
        <Field label={T.mrpLabel}><input data-testid="product-mrp-input" type="number" inputMode="decimal" min="0" step="0.01" className="pd-input" value={f.mrp} onChange={set("mrp")} /></Field>
        <Field label={T.stockQty}><input data-testid="product-stock-input" type="number" inputMode="numeric" min="0" step="1" className="pd-input" value={f.stock} onChange={set("stock")} /></Field>
      </div>
      <Field label={T.photos}><ImageUploader testId="product-photos" max={3} value={f.photos} onChange={(photos) => setF({ ...f, photos })} /></Field>
      <div className="flex items-center justify-between gap-3 rounded-xl border border-[var(--pd-border)] p-3">
        <span className="text-sm">{T.isActive}</span>
        <Switch data-testid="product-active-switch" checked={f.is_active} onCheckedChange={(v) => setF({ ...f, is_active: v })} />
      </div>
      {error && <p data-testid="product-form-error" role="alert" className="text-sm rounded-xl bg-[#FEF2F2] text-[#991B1B] border border-[#FECACA] px-3 py-2">{error}</p>}
      <div className="flex gap-3">
        <button type="button" data-testid="product-form-cancel" onClick={onClose} className="h-12 px-5 rounded-xl border border-[var(--pd-border)] bg-white font-medium">{T.cancel}</button>
        <button data-testid="product-form-submit" disabled={busy} className="pd-btn flex-1">{busy ? t.auth.working : T.submit}</button>
      </div>
    </form>
  );
};
