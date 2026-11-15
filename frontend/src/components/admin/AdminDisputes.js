import { useState } from "react";
import { Link } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import { toast } from "sonner";
import { api, apiError, fileUrl, formatINR } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import { t } from "@/translations/strings";

const X = t.admin.ops;
const O = t.orders;

export const AdminDisputes = () => {
  const [status, setStatus] = useState("open");
  const { data } = useApi(`/admin/disputes${status ? `?status=${status}` : ""}`);
  return (
    <div className="space-y-4">
      <div className="flex gap-2">
        {[["open", X.open], ["resolved", X.resolved], ["", X.all]].map(([k, label]) => (
          <button key={k || "all"} data-testid={`disputes-filter-${k || "all"}`} onClick={() => setStatus(k)}
            className={`h-9 px-3 rounded-full text-sm font-medium border ${status === k ? "bg-[var(--pd-brand)] text-white border-[var(--pd-brand)]" : "bg-white border-[var(--pd-border)]"}`}>{label}</button>
        ))}
      </div>
      {data && !data.length && <p data-testid="disputes-empty" className="text-sm text-[var(--pd-muted)]">{X.noDisputes}</p>}
      <ul data-testid="disputes-list" className="space-y-2">
        {data?.map((d) => (
          <li key={d.id}><Link to={`/admin/disputes/${d.id}`} data-testid={`dispute-row-${d.id}`} className="pd-card p-3 flex items-center justify-between gap-3 hover:border-[var(--pd-brand)]">
            <div className="min-w-0"><p className="font-semibold">{O.problemTypes[d.type]} · <span className="font-mono">{d.order_number}</span></p>
              <p className="text-xs text-[var(--pd-muted)] truncate">{d.shop_name} · {new Date(d.created_at).toLocaleString("en-IN")}</p></div>
            <span className={`pd-badge border ${d.status === "open" ? "bg-[#FEF3C7] text-[#92400E] border-[#FDE68A]" : "bg-[#ECFDF5] text-[#065F46] border-[#A7F3D0]"}`}>{d.status === "open" ? X.open : X.resolved}</span>
          </Link></li>
        ))}
      </ul>
    </div>
  );
};

export const AdminDisputeDetail = ({ id }) => {
  const { data: d, setData } = useApi(`/admin/disputes/${id}`);
  const [text, setText] = useState("");
  const [r, setR] = useState({ decision: "refund_full", amount: "", note: "" });
  if (!d) return null;

  const post = async (path, body) => {
    try { const { data } = await api.post(`/admin/disputes/${id}/${path}`, body); setData(data); toast.success(X.done); return true; }
    catch (e) { toast.error(apiError(e)); return false; }
  };
  const resolve = () => {
    if (r.decision === "refund_partial" && !(Number(r.amount) > 0)) return toast.error(X.errAmount);
    post("resolve", { decision: r.decision, amount: r.decision === "refund_partial" ? Number(r.amount) : null, note: r.note });
  };

  return (
    <div className="space-y-4 max-w-2xl">
      <Link to="/admin/disputes" className="inline-flex items-center gap-1 text-sm font-semibold text-[var(--pd-brand)]"><ArrowLeft size={16} />{X.disputes}</Link>
      <section data-testid="dispute-detail" className="pd-card space-y-2 text-sm">
        <p className="font-heading text-lg font-semibold">{O.problemTypes[d.type]}</p>
        <p>{X.order}: <Link to={`/admin/orders/${d.order_id}`} className="font-mono font-semibold text-[var(--pd-brand)]">{d.order_number}</Link> · {d.shop_name} · {formatINR(d.order_total)}</p>
        <p>{X.buyer}: {d.buyer?.name} · <span className="font-mono">{d.buyer?.mobile}</span></p>
        {d.note && <p className="rounded-xl bg-[var(--pd-subtle)] p-3">{d.note}</p>}
        {d.photo && <img src={fileUrl(d.photo)} alt="" className="h-40 rounded-xl object-cover" />}
        <p className="text-xs text-[var(--pd-muted)]">{X.reported} {new Date(d.created_at).toLocaleString("en-IN")}</p>
      </section>
      <section className="pd-card space-y-3">
        <p className="font-heading font-semibold">{X.notes}</p>
        <ul data-testid="dispute-notes" className="text-sm space-y-1.5">{d.notes.map((n, i) => <li key={i}>{n.text} <span className="text-xs text-[var(--pd-muted)]">– {n.admin_name}, {new Date(n.at).toLocaleString("en-IN")}</span></li>)}</ul>
        <div className="flex gap-2">
          <input data-testid="dispute-note-input" className="pd-input h-11 text-sm" value={text} onChange={(e) => setText(e.target.value)} placeholder={X.notePh} />
          <button data-testid="btn-add-dispute-note" disabled={!text.trim()} onClick={async () => { if (await post("notes", { text })) setText(""); }} className="pd-btn h-11 px-4 shrink-0 disabled:opacity-50">{X.addNote}</button>
        </div>
      </section>
      <section className="pd-card space-y-3">
        <p className="font-heading font-semibold">{X.outcome}</p>
        {d.outcome ? (
          <p data-testid="dispute-outcome" className="text-sm">{O.outcomes[d.outcome.decision]}{d.outcome.amount ? ` – ${formatINR(d.outcome.amount)}` : ""}{d.outcome.note ? ` · ${d.outcome.note}` : ""} <span className="text-xs text-[var(--pd-muted)]">{X.by} {d.outcome.admin_name}</span></p>
        ) : (
          <>
            <div className="grid grid-cols-3 gap-2">
              {Object.entries(O.outcomes).map(([k, label]) => (
                <button key={k} data-testid={`dispute-decision-${k}`} onClick={() => setR({ ...r, decision: k })}
                  className={`min-h-10 px-2 rounded-xl border text-xs font-semibold ${r.decision === k ? "border-[var(--pd-brand)] bg-[#FFF4ED] text-[var(--pd-brand)]" : "border-[var(--pd-border)]"}`}>{label}</button>
              ))}
            </div>
            {r.decision === "refund_partial" && <input data-testid="dispute-amount-input" type="number" min="1" className="pd-input h-11" value={r.amount} onChange={(e) => setR({ ...r, amount: e.target.value })} placeholder={X.amount} />}
            <input data-testid="dispute-resolve-note" className="pd-input h-11 text-sm" value={r.note} onChange={(e) => setR({ ...r, note: e.target.value })} placeholder={X.resolveNote} />
            <button data-testid="btn-resolve-dispute" onClick={resolve} className="pd-btn w-full h-11">{X.resolveDispute}</button>
          </>
        )}
      </section>
    </div>
  );
};
