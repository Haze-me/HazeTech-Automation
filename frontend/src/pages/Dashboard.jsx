import { useQuery } from "@tanstack/react-query";
import { Activity, CalendarClock, MessageCircle, Plus, Sparkles, Star, Trophy, Users } from "lucide-react";
import { Link } from "react-router-dom";
import { MonthlyChart } from "../components/Charts";
import { buttonClass, Card, EmptyState, Loaded, PageHeader, StatCard } from "../components/ui";
import { api } from "../lib/api";
import { formatDateTime } from "../lib/format";

export default function Dashboard() {
  const dashboard = useQuery({ queryKey: ["dashboard"], queryFn: () => api.get("/dashboard") });
  return (
    <>
      <PageHeader title="Dashboard" description="Calculated from your saved records. Deleted leads are not counted.">
        <Link to="/leads" className={buttonClass()}><Plus className="size-4" aria-hidden="true" />Manage leads</Link>
      </PageHeader>
      <Loaded query={dashboard} rows={8}>
        {(d) => {
          const cards = [
            ["Total leads", d.total_leads, "All active records", Users, "/leads"],
            ["New leads", d.new_leads, "Status is New", Sparkles, "/leads?status=new"],
            ["Contacted leads", d.contacted_leads, "Contacted at least once", MessageCircle, "/analytics"],
            ["Interested prospects", d.interested_prospects, "Reached Interested or later", Star, "/analytics"],
            ["Converted clients", d.converted_clients, "Became clients", Trophy, "/leads?status=converted"],
            ["Follow-ups due", d.followups_due, "Today and overdue", CalendarClock, "/follow-ups"],
          ];
          return (
            <div className="space-y-4">
              <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                {cards.map(([label, value, hint, icon, to]) => (
                  <Link key={label} to={to} className="rounded-xl hover:shadow-md"><StatCard {...{ label, value, hint, icon }} /></Link>
                ))}
              </div>
              <div className="grid gap-4 lg:grid-cols-2">
                <Card title="Lead acquisition" description="Last 6 months">
                  <MonthlyChart label="Leads added and converted by month" data={d.lead_acquisition} series={[["added", "Leads added"], ["converted", "Converted"]]} />
                </Card>
                <Card title="Outreach performance" description="Outreach you recorded, and replies">
                  <MonthlyChart label="Outreach recorded and replies by month" data={d.outreach_performance} series={[["recorded", "Outreach recorded"], ["replies", "Replies"]]} />
                </Card>
              </div>
              <Card title="Recent activity">
                {d.recent_activities.length === 0 ? <EmptyState icon={Activity} title="No activity yet">Your actions will be listed here.</EmptyState> : (
                  <ul className="divide-y divide-line text-sm">
                    {d.recent_activities.map((a) => (
                      <li key={a.id} className="flex flex-wrap justify-between gap-1 py-2.5 first:pt-0 last:pb-0">
                        {a.lead_id ? <Link to={`/outreach?lead=${a.lead_id}`} className="hover:text-accent">{a.description}</Link> : <span>{a.description}</span>}
                        <time dateTime={a.created_at} className="text-xs text-muted">{formatDateTime(a.created_at)}</time>
                      </li>
                    ))}
                  </ul>
                )}
              </Card>
            </div>
          );
        }}
      </Loaded>
    </>
  );
}
