import { useEffect, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import { StatusBanner } from "@/components/StatusBanner";
import { PincodeChips } from "@/components/PincodeChips";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { api } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";

// Shared shell for seller / delivery partner: status banner, pincodes, two tabs.
export const RoleDashboard = ({ endpoint, prefix, title, pincodeLabel, noneText, tabs }) => {
  const { user } = useAuth();
  const [data, setData] = useState(null);
  useEffect(() => { api.get(endpoint).then((r) => setData(r.data)).catch(() => {}); }, [endpoint]);
  const status = data?.status || user.status;

  return (
    <div className="min-h-screen">
      <AppHeader />
      <main className="mx-auto max-w-5xl px-4 py-6 space-y-6">
        <div>
          <p className="text-sm text-[var(--pd-muted)]">{user.name}</p>
          <h1 className="font-heading text-2xl sm:text-3xl font-bold">{title}</h1>
        </div>
        <StatusBanner status={status} testId={`${prefix}-account-status-banner`} />
        <section className="space-y-2">
          <p className="text-sm font-medium text-[var(--pd-text2)]">{pincodeLabel}</p>
          <PincodeChips testId={`${prefix}-pincodes-list`} pincodes={data?.pincodes || user.pincodes || []} emptyText={noneText} />
        </section>
        <Tabs defaultValue={tabs[0].value}>
          <TabsList className="w-full grid grid-cols-2 h-11 bg-[var(--pd-subtle)] rounded-xl">
            {tabs.map((tb) => (
              <TabsTrigger key={tb.value} value={tb.value} data-testid={`tab-${prefix}-${tb.value}`} className="rounded-lg h-9">{tb.label}</TabsTrigger>
            ))}
          </TabsList>
          {tabs.map((tb) => <TabsContent key={tb.value} value={tb.value} className="mt-4">{tb.content}</TabsContent>)}
        </Tabs>
      </main>
    </div>
  );
};
