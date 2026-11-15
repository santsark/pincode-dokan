import { useState } from "react";
import { RoleDashboard } from "@/components/RoleDashboard";
import { FullLoader } from "@/components/ProtectedRoute";
import { PartnerProfileForm } from "@/components/delivery/PartnerProfileForm";
import { PartnerSummary } from "@/components/delivery/PartnerSummary";
import { JobsTab } from "@/components/delivery/JobsTab";
import { EarningsTab } from "@/components/delivery/EarningsTab";
import { useApi } from "@/hooks/useApi";
import { t } from "@/translations/strings";

export default function DeliveryDashboard() {
  const d = t.delivery;
  const { data, reload } = useApi("/delivery/dashboard");
  const [editing, setEditing] = useState(false);

  if (!data) return <FullLoader />;
  if (!data.profile || editing) {
    return <PartnerProfileForm initial={data.profile} onCancel={data.profile ? () => setEditing(false) : null}
      onSaved={() => { setEditing(false); reload(); }} />;
  }
  const approved = data.status === "approved";
  return (
    <RoleDashboard data={data} prefix="delivery" title={d.title} pincodeLabel={d.zones} noneText={d.none}
      extra={<PartnerSummary data={data} onEdit={() => setEditing(true)} onChange={reload} />}
      tabs={[
        { value: "jobs", label: d.jobs, content: <JobsTab approved={approved} online={data.profile.is_online} /> },
        { value: "earnings", label: d.earnings, content: <EarningsTab /> },
      ]} />
  );
}
