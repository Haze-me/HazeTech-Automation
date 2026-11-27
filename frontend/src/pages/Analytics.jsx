import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { BreakdownList, MonthlyChart } from "../components/Charts";
import { Card, Loaded, PageHeader, StatCard, Tabs } from "../components/ui";
import { api } from "../lib/api";

export default function Analytics() {
  const analytics = useQuery({ queryKey: ["analytics"], queryFn: () => api.get("/analytics") });
  const [place, setPlace] = useState("by_state");
  return (
    <>
      <PageHeader title="Analytics" description="Calculated from your saved records. Deleted leads are not counted." />
      <Loaded query={analytics} rows={8}>
        {(a) => (
          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
              <StatCard label="Total prospects" value={a.total_prospects} />
              <StatCard label="Prospects contacted" value={a.contacted} />
              <StatCard label="Response rate" value={`${a.response_rate}%`} hint={`${a.replied} of ${a.contacted} contacted replied`} />
              <StatCard label="Interested prospects" value={a.interested} hint="Reached Interested or later" />
              <StatCard label="Proposals sent" value={a.proposals_sent} />
              <StatCard label="Converted clients" value={a.converted} />
              <StatCard label="Conversion rate" value={`${a.conversion_rate}%`} hint={`${a.converted} of ${a.total_prospects} prospects`} />
            </div>
            <Card title="Monthly outreach performance" description="Last 12 months, Nigerian time. Replies are counted in the month you recorded them.">
              <MonthlyChart label="Outreach recorded and replies by month" data={a.monthly_outreach} series={[["recorded", "Outreach recorded"], ["replies", "Replies"]]} />
            </Card>
            <div className="grid items-start gap-4 lg:grid-cols-2">
              <Card title="Leads by industry"><BreakdownList data={a.by_industry} /></Card>
              <Card title="Leads by location">
                <Tabs label="Location type" value={place} onChange={setPlace} tabs={[["by_state", "State"], ["by_city", "City"]]} />
                <BreakdownList data={a[place]} />
              </Card>
            </div>
            <p className="text-xs text-muted">A lead counts as contacted, replied, interested or proposal sent once it has reached that stage, even if it has moved on. Moving a status backwards is treated as a correction.</p>
          </div>
        )}
      </Loaded>
    </>
  );
}
