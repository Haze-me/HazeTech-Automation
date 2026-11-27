import { keepPreviousData, useQuery } from "@tanstack/react-query";
import {
  ArrowDown, ArrowUp, CalendarPlus, Download, ExternalLink, Pencil, Plus, RotateCcw, Search, Send, Trash2, Upload, Users,
} from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ScheduleDialog } from "../components/FollowUpDialog";
import ImportDialog from "../components/ImportDialog";
import LeadForm from "../components/LeadForm";
import {
  Badge, Button, buttonClass, ConfirmDialog, EmptyState, Input, Loaded, Options, PageHeader, Pagination, Tabs,
} from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { api } from "../lib/api";
import { LEAD_STATUS, STATUS_TONE, WEBSITE_STATUS } from "../lib/constants";
import { formatDate, formatDateTime, lagosToday } from "../lib/format";
import { useDebounced, useSave } from "../lib/hooks";

const FILTERS = ["search", "industry", "state", "city", "website_status", "status"];
const COLUMNS = [
  ["business_name", "Business"], ["city", "Location"], ["status", "Status"],
  ["last_contacted_at", "Last contacted"], ["next_follow_up_date", "Next follow-up"], ["created_at", "Added"],
];

function RowActions({ lead, archived, onAction }) {
  const label = (text) => ({ "aria-label": `${text} ${lead.business_name}`, title: text });
  if (archived) {
    return (
      <div className="flex gap-1">
        <Button variant="secondary" size="sm" icon={RotateCcw} onClick={() => onAction("restore", lead)}>Restore</Button>
        <Button variant="danger" size="sm" onClick={() => onAction("erase", lead)}>Erase</Button>
      </div>
    );
  }
  return (
    <div className="flex gap-1">
      <Link to={`/outreach?lead=${lead.id}`} className={buttonClass("ghost", "sm")} {...label("Message")}><Send className="size-4" /></Link>
      <Button variant="ghost" size="sm" onClick={() => onAction("followup", lead)} {...label("Schedule follow-up for")}><CalendarPlus className="size-4" /></Button>
      <Button variant="ghost" size="sm" onClick={() => onAction("edit", lead)} {...label("Edit")}><Pencil className="size-4" /></Button>
      <Button variant="ghost" size="sm" onClick={() => onAction("delete", lead)} {...label("Delete")}><Trash2 className="size-4" /></Button>
    </div>
  );
}

function Flags({ lead }) {
  return (
    <span className="flex flex-wrap gap-1">
      <Badge tone={STATUS_TONE[lead.status]}>{LEAD_STATUS[lead.status]}</Badge>
      {lead.do_not_contact && <Badge tone="danger">Do not contact</Badge>}
      {lead.consent_status === "opted_in" && <Badge tone="accent">Opted in</Badge>}
      {lead.consent_status === "opted_out" && <Badge tone="danger">Opted out</Badge>}
    </span>
  );
}

function Due({ date }) {
  if (!date) return "—";
  const overdue = date < lagosToday();
  return <span className={overdue ? "font-medium text-danger" : ""}>{formatDate(date)}{overdue && " (overdue)"}</span>;
}

function BusinessCell({ lead }) {
  return (
    <>
      <p className="font-medium">{lead.business_name}</p>
      <p className="text-xs text-muted">{[lead.contact_person, lead.industry].filter(Boolean).join(" · ")}</p>
      <p className="text-xs text-muted">{lead.whatsapp || lead.phone || lead.email}</p>
      <p className="flex items-center gap-1 text-xs text-muted">
        {WEBSITE_STATUS[lead.website_status]}
        {lead.website_url && (
          <a href={lead.website_url} target="_blank" rel="noopener noreferrer" aria-label={`Open website of ${lead.business_name}`} className="text-accent">
            <ExternalLink className="size-3" />
          </a>
        )}
      </p>
    </>
  );
}

function EraseDialog({ lead, onClose }) {
  const [name, setName] = useState("");
  const erase = useSave(() => api.post(`/leads/${lead.id}/erase`, { confirm_name: name }),
    { success: "Lead permanently erased", onSuccess: onClose });
  return (
    <ConfirmDialog title="Permanently erase this lead?" danger confirmLabel="Erase permanently" onClose={onClose}
      loading={erase.isPending} disabled={name.trim().toLowerCase() !== lead.business_name.toLowerCase()} onConfirm={() => erase.mutate()}>
      <p className="mb-3">This removes <strong className="text-ink">{lead.business_name}</strong> with its messages, follow-ups,
        conversations and activity. It cannot be undone. Use it for data-erasure requests. Once erased, the app can no longer
        warn you if the same contact is added again.</p>
      <Input label="Type the business name to confirm" value={name} onChange={(e) => setName(e.target.value)} />
    </ConfirmDialog>
  );
}

export default function Leads() {
  const { user } = useAuth();
  const toast = useToast();
  const [params, setParams] = useSearchParams();
  const [dialog, setDialog] = useState(null);

  const archived = params.get("view") === "deleted";
  const page = Math.max(1, Number(params.get("page")) || 1);
  const sort = params.get("sort") || "created_at";
  const direction = params.get("direction") || "desc";
  const filters = Object.fromEntries(FILTERS.map((k) => [k, params.get(k) || ""]));
  const active = FILTERS.some((k) => filters[k]);

  const update = (changes) => {
    setParams((current) => {
      const next = new URLSearchParams(current);
      if (!("page" in changes)) next.delete("page");
      Object.entries(changes).forEach(([k, v]) => (v ? next.set(k, v) : next.delete(k)));
      return next;
    }, { replace: true });
  };

  const [search, setSearch] = useState(filters.search);
  const debounced = useDebounced(search);
  useEffect(() => {
    if (debounced !== (params.get("search") || "")) update({ search: debounced });
    // Only typing should push to the address bar.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debounced]);

  const pageSize = user.preferences?.page_size || 20;
  const request = { ...filters, archived, sort, direction };
  const leads = useQuery({
    queryKey: ["leads", request, page, pageSize],
    queryFn: () => api.get("/leads", { ...request, page, page_size: pageSize }),
    placeholderData: keepPreviousData,
  });
  const options = useQuery({ queryKey: ["lead-options"], queryFn: () => api.get("/leads/options") });

  // Deleting the last row of the last page would otherwise leave an empty page.
  const beyondEnd = leads.data && !leads.data.items.length && leads.data.total > 0 && page > 1;
  useEffect(() => {
    if (beyondEnd) update({ page: String(page - 1) });
  });

  const remove = useSave((lead) => api.delete(`/leads/${lead.id}`), { success: "Lead deleted", onSuccess: () => setDialog(null) });
  const restore = useSave((lead) => api.post(`/leads/${lead.id}/restore`), { success: "Lead restored" });
  const onAction = (type, lead) => (type === "restore" ? restore.mutate(lead) : setDialog({ type, lead }));
  const close = () => setDialog(null);
  const sortBy = (column) => update({ sort: column, direction: sort === column && direction === "asc" ? "desc" : "asc" });

  const select = (name, values, placeholder) => (
    <select className="input" aria-label={placeholder} value={filters[name]} onChange={(e) => update({ [name]: e.target.value })}>
      <Options options={values} placeholder={placeholder} />
    </select>
  );

  return (
    <>
      <PageHeader title="Leads" description="Businesses you are prospecting.">
        <Button variant="secondary" icon={Upload} onClick={() => setDialog({ type: "import" })}>Import</Button>
        <Button variant="secondary" icon={Download}
          onClick={() => api.download("/leads/export", request, `hazetech-leads-${lagosToday()}.csv`).catch((e) => toast.error(e.message))}>
          Export
        </Button>
        <Button icon={Plus} onClick={() => setDialog({ type: "add" })}>Add lead</Button>
      </PageHeader>

      <Tabs label="Lead views" value={archived ? "deleted" : ""} tabs={[["", "Active"], ["deleted", "Deleted"]]}
        onChange={(view) => update({ view })} />

      <div className="rounded-xl border border-line bg-surface shadow-xs">
        <div className="grid gap-2 border-b border-line p-3 sm:grid-cols-2 lg:grid-cols-6">
          <div className="relative sm:col-span-2 lg:col-span-6">
            <Search className="absolute top-3 left-3 size-4 text-muted" aria-hidden="true" />
            <input className="input pl-9!" type="search" aria-label="Search leads" maxLength={100}
              placeholder="Search business, contact, number, email, city…" value={search} onChange={(e) => setSearch(e.target.value)} />
          </div>
          {select("status", LEAD_STATUS, "All statuses")}
          {select("website_status", WEBSITE_STATUS, "All website statuses")}
          {select("industry", options.data?.industries || [], "All industries")}
          {select("state", options.data?.states || [], "All states")}
          {select("city", options.data?.cities || [], "All cities")}
          <select className="input" aria-label="Sort by" value={`${sort}:${direction}`}
            onChange={(e) => { const [s, d] = e.target.value.split(":"); update({ sort: s, direction: d }); }}>
            <option value="created_at:desc">Newest first</option>
            <option value="created_at:asc">Oldest first</option>
            <option value="business_name:asc">Name A–Z</option>
            <option value="business_name:desc">Name Z–A</option>
            <option value="city:asc">City A–Z</option>
            <option value="city:desc">City Z–A</option>
            <option value="status:asc">Status A–Z</option>
            <option value="status:desc">Status Z–A</option>
            <option value="last_contacted_at:desc">Recently contacted</option>
            <option value="last_contacted_at:asc">Least recently contacted</option>
            <option value="next_follow_up_date:asc">Follow-up soonest</option>
            <option value="next_follow_up_date:desc">Follow-up latest</option>
          </select>
        </div>

        <Loaded query={leads} rows={6}>
          {(data) => data.items.length === 0 ? (
            <EmptyState icon={Users}
              title={active ? "No leads match these filters" : archived ? "No deleted leads" : "No leads yet"}
              action={active
                ? <Button variant="secondary" onClick={() => { setSearch(""); update(Object.fromEntries(FILTERS.map((k) => [k, ""]))); }}>Clear filters</Button>
                : !archived && <Button icon={Plus} onClick={() => setDialog({ type: "add" })}>Add your first lead</Button>}>
              {!active && !archived && "Add a business yourself, or import a CSV file."}
            </EmptyState>
          ) : (
            <div aria-busy={leads.isPlaceholderData} className={leads.isPlaceholderData ? "opacity-60" : ""}>
              <div className="hidden overflow-x-auto lg:block">
                <table className="w-full text-left text-sm">
                  <thead className="bg-subtle text-xs text-muted">
                    <tr>
                      {COLUMNS.map(([key, text]) => (
                        <th key={key} className="px-3 py-2 font-medium" aria-sort={sort === key ? (direction === "asc" ? "ascending" : "descending") : "none"}>
                          <button type="button" className="inline-flex items-center gap-1 hover:text-ink" onClick={() => sortBy(key)}>
                            {text}{sort === key && (direction === "asc" ? <ArrowUp className="size-3" /> : <ArrowDown className="size-3" />)}
                          </button>
                        </th>
                      ))}
                      <th className="px-3 py-2"><span className="sr-only">Actions</span></th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.items.map((lead) => (
                      <tr key={lead.id} className="border-t border-line align-top hover:bg-subtle/50">
                        <td className="px-3 py-3"><BusinessCell lead={lead} /></td>
                        <td className="px-3 py-3">{[lead.city, lead.state].filter(Boolean).join(", ") || "—"}</td>
                        <td className="px-3 py-3"><Flags lead={lead} /></td>
                        <td className="px-3 py-3 text-muted">{formatDateTime(lead.last_contacted_at)}</td>
                        <td className="px-3 py-3"><Due date={lead.next_follow_up_date} /></td>
                        <td className="px-3 py-3 text-muted">{formatDateTime(lead.created_at)}</td>
                        <td className="px-3 py-3"><RowActions lead={lead} archived={archived} onAction={onAction} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <ul className="divide-y divide-line lg:hidden">
                {data.items.map((lead) => (
                  <li key={lead.id} className="space-y-2 p-4 text-sm">
                    <BusinessCell lead={lead} />
                    <p className="text-muted">{[lead.city, lead.state].filter(Boolean).join(", ")}</p>
                    <Flags lead={lead} />
                    {lead.next_follow_up_date && <p>Follow-up: <Due date={lead.next_follow_up_date} /></p>}
                    <RowActions lead={lead} archived={archived} onAction={onAction} />
                  </li>
                ))}
              </ul>
              <Pagination page={page} pageSize={pageSize} total={data.total} onChange={(p) => update({ page: String(p) })} />
            </div>
          )}
        </Loaded>
      </div>

      {dialog?.type === "add" && <LeadForm onClose={close} />}
      {dialog?.type === "edit" && <LeadForm lead={dialog.lead} onClose={close} />}
      {dialog?.type === "import" && <ImportDialog onClose={close} />}
      {dialog?.type === "followup" && <ScheduleDialog lead={dialog.lead} onClose={close} />}
      {dialog?.type === "erase" && <EraseDialog lead={dialog.lead} onClose={close} />}
      {dialog?.type === "delete" && (
        <ConfirmDialog title="Delete this lead?" danger confirmLabel="Delete lead" onClose={close}
          loading={remove.isPending} onConfirm={() => remove.mutate(dialog.lead)}>
          <strong className="text-ink">{dialog.lead.business_name}</strong> will move to the Deleted view and leave your
          reports. Its history is kept and you can restore it.
        </ConfirmDialog>
      )}
    </>
  );
}
