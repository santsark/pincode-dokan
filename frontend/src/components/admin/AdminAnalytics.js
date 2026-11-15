import { useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { formatINR } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import { Filters, toQuery } from "@/components/admin/AdminOrders";
import { t } from "@/translations/strings";

const X = t.admin.ops;

const Card = ({ k, label, value }) => (
  <div data-testid={`analytics-${k}`} className="pd-card p-3 sm:p-4">
    <p className="text-xs text-[var(--pd-muted)]">{label}</p>
    <p className="font-heading text-xl sm:text-2xl font-bold mt-1">{value}</p>
  </div>
);

export const AdminAnalytics = () => {
  const [f, setF] = useState({});
  const qs = toQuery(f);
  const { data: a } = useApi(`/admin/analytics${qs ? `?${qs}` : ""}`);
  return (
    <div className="space-y-4">
      <Filters f={f} setF={setF} fields={[]} />
      {a && (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-2">
            <Card k="orders" label={t.admin.nav.orders} value={a.orders} />
            <Card k="gmv" label={X.gmv} value={formatINR(a.gmv)} />
            <Card k="active-sellers" label={X.activeSellers} value={a.active_sellers} />
            <Card k="active-partners" label={X.activePartners} value={`${a.active_partners} (${a.online_partners} ${X.online})`} />
            <Card k="avg-delivery" label={X.avgDelivery} value={a.avg_delivery_minutes == null ? "\u2014" : `${a.avg_delivery_minutes} ${X.minutes}`} />
            <Card k="cancel-rate" label={X.cancelRate} value={`${a.cancellation_rate}%`} />
            <Card k="repeat-rate" label={X.repeatRate} value={`${a.repeat_buyer_rate}%`} />
            <Card k="delivered" label={X.delivered} value={a.delivered} />
          </div>
          <section className="pd-card space-y-2">
            <p className="font-heading font-semibold">{X.daily}</p>
            <div data-testid="analytics-daily-chart" className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={a.daily}><CartesianGrid strokeDasharray="3 3" stroke="#E7DFD5" /><XAxis dataKey="date" fontSize={11} /><YAxis allowDecimals={false} fontSize={11} width={28} /><Tooltip /><Bar dataKey="orders" fill="#C2410C" radius={[6, 6, 0, 0]} /></BarChart>
              </ResponsiveContainer>
            </div>
          </section>
          <section className="pd-card space-y-2">
            <p className="font-heading font-semibold">{X.byStatus}</p>
            <ul data-testid="analytics-by-status" className="grid grid-cols-2 sm:grid-cols-3 gap-1 text-sm">
              {Object.entries(a.by_status).map(([k, v]) => <li key={k} className="flex justify-between gap-2 rounded-lg bg-[var(--pd-subtle)] px-3 py-1.5"><span>{t.orders.status[k] || k}</span><b>{v}</b></li>)}
            </ul>
          </section>
        </>
      )}
    </div>
  );
};
