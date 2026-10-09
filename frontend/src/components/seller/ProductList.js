import { useEffect, useState } from "react";
import { Package, Plus, Search } from "lucide-react";
import { api } from "@/lib/api";
import { EmptyState } from "@/components/EmptyState";
import { ProductRow } from "@/components/seller/ProductRow";
import { ProductFormDialog } from "@/components/seller/ProductFormDialog";
import { t } from "@/translations/strings";

const T = t.products;

export const ProductList = () => {
  const [items, setItems] = useState(null);
  const [q, setQ] = useState("");
  const [editing, setEditing] = useState(undefined); // undefined = closed, null = new

  const load = (query = q) => api.get("/seller/products", { params: { q: query || undefined } }).then((r) => setItems(r.data)).catch(() => setItems([]));
  useEffect(() => { const h = setTimeout(() => load(q), 250); return () => clearTimeout(h); }, [q]); // eslint-disable-line react-hooks/exhaustive-deps

  const replace = (p) => setItems((list) => list.map((x) => (x.id === p.id ? p : x)));

  return (
    <div className="space-y-4">
      <div className="flex gap-2">
        <div className="relative flex-1 min-w-0">
          <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-[var(--pd-muted)]" />
          <input data-testid="product-search-input" className="pd-input pl-9" value={q} onChange={(e) => setQ(e.target.value)} placeholder={T.searchPh} />
        </div>
        <button data-testid="btn-add-product" onClick={() => setEditing(null)} className="pd-btn px-4 shrink-0 inline-flex items-center gap-1.5"><Plus size={18} /><span className="hidden sm:inline">{T.add}</span></button>
      </div>
      {items && !items.length && (
        q ? <p data-testid="product-search-empty" className="text-sm text-[var(--pd-muted)]">{T.noMatch}</p>
          : <EmptyState testId="seller-empty-products-state" icon={Package} title={T.empty} body={T.emptyBody} />
      )}
      <ul data-testid="product-list" className="space-y-3">
        {items?.map((p) => <ProductRow key={`${p.id}-${p.updated_at}`} p={p} onChange={replace} onEdit={setEditing} onDeleted={(id) => setItems((l) => l.filter((x) => x.id !== id))} />)}
      </ul>
      <ProductFormDialog open={editing !== undefined} product={editing} onClose={() => setEditing(undefined)} onSaved={() => { setEditing(undefined); load(); }} />
    </div>
  );
};
