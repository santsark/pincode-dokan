import { Bike, Wallet } from "lucide-react";
import { RoleDashboard } from "@/components/RoleDashboard";
import { EmptyState } from "@/components/EmptyState";
import { formatINR } from "@/lib/api";
import { t } from "@/translations/strings";

const Earnings = () => (
  <div className="space-y-4">
    <div data-testid="delivery-total-earnings-card" className="pd-card">
      <p className="text-sm text-[var(--pd-muted)]">{t.delivery.totalEarnings}</p>
      <p className="font-heading text-3xl font-bold text-[var(--pd-brand)] mt-1">{formatINR(0)}</p>
    </div>
    <EmptyState testId="delivery-empty-earnings-state" icon={Wallet} title={t.delivery.payoutsEmpty} body={t.delivery.payoutsBody} />
  </div>
);

export default function DeliveryDashboard() {
  const d = t.delivery;
  return (
    <RoleDashboard endpoint="/delivery/dashboard" prefix="delivery" title={d.title} pincodeLabel={d.zones} noneText={d.none}
      tabs={[
        { value: "jobs", label: d.jobs, content: <EmptyState testId="delivery-empty-jobs-state" icon={Bike} title={d.jobsEmpty} body={d.jobsBody} /> },
        { value: "earnings", label: d.earnings, content: <Earnings /> },
      ]} />
  );
}
