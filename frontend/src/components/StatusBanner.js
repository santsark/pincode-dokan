import { Clock, CheckCircle2, XCircle, Ban } from "lucide-react";
import { t } from "@/translations/strings";
import { useAuth } from "@/context/AuthContext";

const STYLES = {
  pending_approval: ["bg-[#FEF3C7] text-[#92400E] border-[#FDE68A]", Clock],
  approved: ["bg-[#ECFDF5] text-[#065F46] border-[#A7F3D0]", CheckCircle2],
  rejected: ["bg-[#FEF2F2] text-[#991B1B] border-[#FECACA]", XCircle],
  suspended: ["bg-[#F5F3FF] text-[#5B21B6] border-[#DDD6FE]", Ban],
};

export const StatusBanner = ({ status, testId }) => {
  const { user } = useAuth();
  const entry = STYLES[status];
  if (!entry) return null;
  const [cls, Icon] = entry;
  const copy = t.banners[status];
  return (
    <div data-testid={testId} data-status={status} className={`pd-rise rounded-2xl border p-4 flex items-start gap-3 ${cls}`}>
      <Icon size={20} className="shrink-0 mt-0.5" />
      <div className="min-w-0">
        <p className="font-heading font-semibold text-base">{copy.title}</p>
        <p className="text-sm opacity-90 mt-0.5">{copy.body}</p>
        {status === "suspended" && user?.status_reason && <p data-testid="suspension-reason" className="text-sm mt-1 font-medium">{t.admin.ops.reason}: {user.status_reason}</p>}
      </div>
    </div>
  );
};
