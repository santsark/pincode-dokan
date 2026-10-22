import { useState } from "react";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { t } from "@/translations/strings";

const S = t.sellerOrders;

export const ReasonDialog = ({ open, title, onClose, onConfirm }) => {
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");
  const submit = async () => {
    if (reason.trim().length < 3) return setError(S.errReason);
    const err = await onConfirm(reason.trim());
    if (err) setError(err); else { setReason(""); setError(""); }
  };
  return (
    <Dialog open={open} onOpenChange={(o) => { if (!o) { setReason(""); setError(""); onClose(); } }}>
      <DialogContent aria-describedby={undefined} data-testid="order-reason-dialog" className="rounded-2xl w-[calc(100vw-2rem)] max-w-md">
        <DialogHeader><DialogTitle className="font-heading">{title}</DialogTitle></DialogHeader>
        <label className="block space-y-1.5">
          <span className="text-sm font-medium text-[var(--pd-text2)]">{S.reasonLabel}</span>
          <textarea data-testid="order-reason-input" rows={3} className="pd-input h-auto py-3" value={reason} onChange={(e) => setReason(e.target.value)} placeholder={S.reasonPh} />
        </label>
        {error && <p data-testid="order-reason-error" role="alert" className="text-sm text-[#991B1B]">{error}</p>}
        <div className="flex gap-2">
          <button data-testid="order-reason-cancel" onClick={onClose} className="h-11 px-4 rounded-xl border border-[var(--pd-border)]">{S.back}</button>
          <button data-testid="order-reason-confirm" onClick={submit} className="flex-1 h-11 rounded-xl bg-[#991B1B] text-white font-semibold">{S.confirm}</button>
        </div>
      </DialogContent>
    </Dialog>
  );
};
