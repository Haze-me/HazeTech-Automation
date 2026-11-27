import { useQuery } from "@tanstack/react-query";
import { CalendarCheck, Check, Send } from "lucide-react";
import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { CompleteDialog, ScheduleDialog } from "../components/FollowUpDialog";
import { Badge, Button, buttonClass, ConfirmDialog, EmptyState, Loaded, PageHeader, Pagination, Tabs } from "../components/ui";
import { api } from "../lib/api";
import { formatDate, formatDateTime } from "../lib/format";
import { useSave } from "../lib/hooks";

const BUCKETS = { overdue: "Overdue", today: "Due today", upcoming: "Upcoming", completed: "Completed" };
const EMPTY = { overdue: "Nothing is overdue", today: "Nothing is due today", upcoming: "No upcoming follow-ups", completed: "No completed follow-ups yet" };

export default function FollowUps() {
  const [params, setParams] = useSearchParams();
  const bucket = BUCKETS[params.get("view")] ? params.get("view") : "today";
  const [page, setPage] = useState(1);
  const [dialog, setDialog] = useState(null);
  const list = useQuery({ queryKey: ["follow-ups", bucket, page], queryFn: () => api.get("/follow-ups", { bucket, page }) });
  const cancel = useSave((item) => api.post(`/follow-ups/${item.id}/cancel`), { success: "Follow-up cancelled", onSuccess: () => setDialog(null) });
  const close = () => setDialog(null);
  const counts = list.data?.counts;

  return (
    <>
      <PageHeader title="Follow-ups" description="Schedule new ones from a lead or from Outreach. Dates use Nigerian time." />
      <Tabs label="Follow-up views" value={bucket} onChange={(view) => { setPage(1); setParams({ view }); }}
        tabs={Object.entries(BUCKETS).map(([key, text]) => [key, counts ? `${text} (${counts[key]})` : text])} />
      <div className="rounded-xl border border-line bg-surface shadow-xs">
        <Loaded query={list}>
          {(data) => data.items.length === 0 ? (
            <EmptyState icon={CalendarCheck} title={EMPTY[bucket]}
              action={data.total > 0 && <Button variant="secondary" onClick={() => setPage(1)}>Go to first page</Button>} />
          ) : (
            <>
              <ul className="divide-y divide-line">
                {data.items.map((item) => (
                  <li key={item.id} className="flex flex-wrap items-start justify-between gap-3 p-4 sm:px-5">
                    <div className="min-w-0 flex-1 basis-72 space-y-1 text-sm">
                      <p className="flex flex-wrap items-center gap-2">
                        <Link to={`/outreach?lead=${item.lead_id}`} className="font-semibold hover:text-accent">{item.lead.business_name}</Link>
                        <Badge tone={bucket === "overdue" ? "danger" : bucket === "today" ? "warn" : "neutral"}>{formatDate(item.due_date)}</Badge>
                        {item.lead.do_not_contact && <Badge tone="danger">Do not contact</Badge>}
                      </p>
                      <p className="text-muted">{[item.lead.contact_person, item.lead.whatsapp || item.lead.phone || "No number"].filter(Boolean).join(" · ")}</p>
                      <p><span className="text-muted">Notes: </span>{item.notes || "None"}</p>
                      <p className="break-words"><span className="text-muted">Previous interaction: </span>
                        {item.previous_interaction ? `${item.previous_interaction} (${formatDateTime(item.previous_interaction_at)})` : "None recorded"}</p>
                      {item.status === "completed" && <p><span className="text-muted">Completed {formatDateTime(item.completed_at)}: </span>{item.outcome || "No outcome noted"}</p>}
                    </div>
                    {item.status === "pending" && (
                      <div className="flex flex-wrap gap-2">
                        <Button size="sm" icon={Check} onClick={() => setDialog({ type: "complete", item })}>Complete</Button>
                        <Button size="sm" variant="secondary" onClick={() => setDialog({ type: "reschedule", item })}>Reschedule</Button>
                        <Link to={`/outreach?lead=${item.lead_id}`} className={buttonClass("secondary", "sm")}><Send className="size-3.5" aria-hidden="true" />Message</Link>
                        <Button size="sm" variant="ghost" onClick={() => setDialog({ type: "cancel", item })}>Cancel</Button>
                      </div>
                    )}
                  </li>
                ))}
              </ul>
              <Pagination page={page} pageSize={data.page_size} total={data.total} onChange={setPage} />
            </>
          )}
        </Loaded>
      </div>
      {dialog?.type === "complete" && <CompleteDialog followUp={dialog.item} onClose={close} />}
      {dialog?.type === "reschedule" && <ScheduleDialog followUp={dialog.item} onClose={close} />}
      {dialog?.type === "cancel" && (
        <ConfirmDialog title="Cancel this follow-up?" danger confirmLabel="Cancel follow-up" onClose={close}
          loading={cancel.isPending} onConfirm={() => cancel.mutate(dialog.item)}>
          The reminder for {dialog.item.lead.business_name} will be removed from your list.
        </ConfirmDialog>
      )}
    </>
  );
}
