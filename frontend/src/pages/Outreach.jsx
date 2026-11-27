import { useQuery } from "@tanstack/react-query";
import { CalendarPlus, ExternalLink, MessageSquare, Pencil, Save, Search, Send, Trash2, Wand2 } from "lucide-react";
import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ScheduleDialog } from "../components/FollowUpDialog";
import {
  Badge, Button, buttonClass, Card, ConfirmDialog, EmptyState, Input, Loaded, Modal, Notice, Options, PageHeader,
  Pagination, Select, Textarea,
} from "../components/ui";
import { useToast } from "../context/ToastContext";
import { api } from "../lib/api";
import { CHANNELS, CONSENT_STATUS, LEAD_STATUS, RESPONSES, STATUS_TONE, WEBSITE_STATUS } from "../lib/constants";
import { formatDate, formatDateTime, lagosInputToIso } from "../lib/format";
import { useDebounced, useSave } from "../lib/hooks";

function LeadPicker({ selectedId, onSelect }) {
  const [search, setSearch] = useState("");
  const term = useDebounced(search);
  const leads = useQuery({
    queryKey: ["lead-picker", term],
    queryFn: () => api.get("/leads", { search: term, page_size: 30, sort: "business_name", direction: "asc" }),
  });
  return (
    <Card title="Select a prospect">
      <div className="relative mb-3">
        <Search className="absolute top-3 left-3 size-4 text-muted" aria-hidden="true" />
        <input className="input pl-9!" type="search" aria-label="Find a prospect" placeholder="Find a prospect…"
          value={search} onChange={(e) => setSearch(e.target.value)} />
      </div>
      <Loaded query={leads}>
        {(data) => data.items.length === 0 ? (
          <p className="text-sm text-muted">No leads found. <Link to="/leads" className="text-accent underline">Go to Leads</Link></p>
        ) : (
          <>
            <ul className="max-h-72 space-y-1 overflow-y-auto lg:max-h-[60vh]">
              {data.items.map((lead) => (
                <li key={lead.id}>
                  <button type="button" onClick={() => onSelect(lead.id)} aria-current={lead.id === selectedId}
                    className={`w-full rounded-lg px-3 py-2 text-left text-sm ${lead.id === selectedId ? "bg-accent-soft" : "hover:bg-subtle"}`}>
                    <span className="block font-medium">{lead.business_name}</span>
                    <span className="block text-xs text-muted">{[LEAD_STATUS[lead.status], lead.city].filter(Boolean).join(" · ")}</span>
                  </button>
                </li>
              ))}
            </ul>
            {data.total > data.items.length && <p className="mt-2 text-xs text-muted">Showing {data.items.length} of {data.total}. Search to find others.</p>}
          </>
        )}
      </Loaded>
    </Card>
  );
}

function LeadInfo({ lead, onSchedule }) {
  const rows = [
    ["Contact", lead.contact_person], ["Industry", lead.industry], ["WhatsApp", lead.whatsapp], ["Phone", lead.phone],
    ["Email", lead.email], ["Location", [lead.city, lead.state].filter(Boolean).join(", ")], ["Address", lead.address],
    ["Source", lead.source], ["Website status", WEBSITE_STATUS[lead.website_status]],
    ["Consent", `${CONSENT_STATUS[lead.consent_status]}${lead.consent_source ? ` (${lead.consent_source})` : ""}`],
    ["Last contacted", lead.last_contacted_at && formatDateTime(lead.last_contacted_at)],
    ["Next follow-up", lead.next_follow_up_date && formatDate(lead.next_follow_up_date)], ["Notes", lead.notes],
  ].filter(([, value]) => value);
  const links = [["Website", lead.website_url], ["Social media", lead.social_url]].filter(([, url]) => url);
  return (
    <Card title={lead.business_name}
      action={<div className="flex items-center gap-2"><Badge tone={STATUS_TONE[lead.status]}>{LEAD_STATUS[lead.status]}</Badge>
        {!lead.archived_at && <Button variant="secondary" size="sm" icon={CalendarPlus} onClick={onSchedule}>Follow-up</Button>}</div>}>
      <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
        {rows.map(([term, value]) => <div key={term}><dt className="text-xs text-muted">{term}</dt><dd className="break-words whitespace-pre-line">{value}</dd></div>)}
        {links.map(([term, url]) => (
          <div key={term}><dt className="text-xs text-muted">{term}</dt>
            <dd><a href={url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 break-all text-accent">{url}<ExternalLink className="size-3 shrink-0" /></a></dd></div>
        ))}
      </dl>
    </Card>
  );
}

// Opening WhatsApp proves nothing, so the user says whether the message was actually sent.
function WhatsAppDialog({ message, link, onClose, onRecorded }) {
  const [opened, setOpened] = useState(false);
  const record = useSave(() => api.post(`/outreach/${message.id}/mark-sent`, {}),
    { success: "Recorded as sent by you", onSuccess: onRecorded });
  return (
    <Modal title="Send in WhatsApp" onClose={onClose}>
      <div className="space-y-4 text-sm">
        <p>This opens WhatsApp with your message filled in, to <strong>+{link.number}</strong> (the lead&apos;s {link.number_source}). <strong>You press send there.</strong></p>
        {message.lead.consent_status === "unknown" && (
          <Notice tone="warn" title="Consent not recorded">Only message people who expect to hear from you. Unwanted messages can get your number restricted.</Notice>
        )}
        <p className="max-h-40 overflow-y-auto rounded-lg bg-subtle p-3 whitespace-pre-wrap">{message.body}</p>
        <a href={link.url} target="_blank" rel="noopener noreferrer" onClick={() => setOpened(true)} className={`${buttonClass()} w-full`}>
          <ExternalLink className="size-4" aria-hidden="true" />Open in WhatsApp
        </a>
        <div className="border-t border-line pt-3">
          <p className="mb-2 text-muted">After you have pressed send, record it. HazeTech cannot check whether it was sent or delivered.</p>
          <div className="flex flex-wrap justify-end gap-2">
            <Button variant="secondary" onClick={onClose}>Not sent, keep draft</Button>
            <Button variant="secondary" disabled={!opened} loading={record.isPending} onClick={() => record.mutate()}>I sent it, record it</Button>
          </div>
        </div>
      </div>
    </Modal>
  );
}

function RecordDialog({ message, onClose, onRecorded }) {
  const [when, setWhen] = useState("");
  const record = useSave(() => api.post(`/outreach/${message.id}/mark-sent`, { sent_at: lagosInputToIso(when) }),
    { success: "Outreach recorded", onSuccess: onRecorded });
  return (
    <Modal title="Record this outreach" onClose={onClose}>
      <form className="space-y-4 text-sm" onSubmit={(e) => { e.preventDefault(); record.mutate(); }}>
        <p>Record that you contacted <strong>{message.lead.business_name}</strong> yourself by: {CHANNELS[message.channel].toLowerCase()}.</p>
        <Input label="When? (Nigerian time)" type="datetime-local" value={when} onChange={(e) => setWhen(e.target.value)} hint="Leave empty for now." />
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" loading={record.isPending}>Record outreach</Button>
        </div>
      </form>
    </Modal>
  );
}

function Composer({ lead, draft, onDone }) {
  const toast = useToast();
  const [body, setBody] = useState(draft?.body || "");
  const [channel, setChannel] = useState(draft?.channel || "whatsapp_manual");
  const [saved, setSaved] = useState(draft || null);
  const [dialog, setDialog] = useState(null);
  const [loadingText, setLoadingText] = useState(false);
  const blocked = lead.do_not_contact || lead.consent_status === "opted_out";

  const saveDraft = () => saved
    ? api.patch(`/outreach/${saved.id}`, { body, channel })
    : api.post("/outreach", { lead_id: lead.id, body, channel });

  const save = useSave(saveDraft, { success: "Draft saved", onSuccess: setSaved });
  // Sending always saves first, so what you send is what gets recorded.
  const prepare = useSave(
    async () => {
      const message = await saveDraft();
      setSaved(message);
      if (message.channel !== "whatsapp_manual") return { type: "record", message };
      return { type: "whatsapp", message, link: await api.get(`/outreach/${message.id}/whatsapp-link`) };
    },
    { onSuccess: setDialog },
  );

  const fill = async (kind) => {
    setLoadingText(true);
    try {
      const result = await api.get(`/outreach/suggestion/${lead.id}`, { kind });
      if (kind === "saved" && !result.has_saved_template) toast.error("Add your own template in Settings → Business first");
      else setBody(result.body);
    } catch (error) {
      toast.error(error.message);
    } finally {
      setLoadingText(false);
    }
  };

  const closeDialog = () => setDialog(null);
  return (
    <Card title={saved ? "Edit draft" : "Prepare a message"}
      action={saved && <Button variant="ghost" size="sm" onClick={onDone}>New message</Button>}>
      <div className="space-y-3">
        {blocked && <Notice tone="danger">This business {lead.do_not_contact ? "is marked “Do not contact”" : "has opted out"}. You can keep drafts, but cannot send or record outreach.</Notice>}
        <Select label="Channel" options={CHANNELS} value={channel} onChange={(e) => setChannel(e.target.value)} />
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" size="sm" icon={Wand2} loading={loadingText} onClick={() => fill("auto")}>Suggested message</Button>
          <Button variant="secondary" size="sm" loading={loadingText} onClick={() => fill("saved")}>My template</Button>
        </div>
        <Textarea label="Message" rows={9} maxLength={4000} value={body} onChange={(e) => setBody(e.target.value)}
          hint={`${body.length}/4000. Suggestions are simple templates filled with this lead's details. Check before sending.`} />
        <div className="flex flex-wrap justify-end gap-2">
          <Button variant="secondary" icon={Save} disabled={!body.trim()} loading={save.isPending} onClick={() => save.mutate()}>Save draft</Button>
          <Button icon={Send} disabled={!body.trim() || blocked} loading={prepare.isPending} onClick={() => prepare.mutate()}>
            {channel === "whatsapp_manual" ? "Continue to WhatsApp" : "Record outreach"}
          </Button>
        </div>
      </div>
      {dialog?.type === "whatsapp" && <WhatsAppDialog message={dialog.message} link={dialog.link} onClose={closeDialog} onRecorded={onDone} />}
      {dialog?.type === "record" && <RecordDialog message={dialog.message} onClose={closeDialog} onRecorded={onDone} />}
    </Card>
  );
}

function ResponseEditor({ message }) {
  const [notes, setNotes] = useState(message.response_notes);
  const save = useSave((change) => api.put(`/outreach/${message.id}/response`,
    { response_status: message.response_status, response_notes: notes, ...change }), { success: "Response updated" });
  return (
    <div className="mt-2 flex flex-wrap items-center gap-2">
      <select className="input w-auto!" aria-label="Response status" value={message.response_status} disabled={save.isPending}
        onChange={(e) => save.mutate({ response_status: e.target.value })}>
        <Options options={RESPONSES} />
      </select>
      <input className="input min-w-40 flex-1" aria-label="Response notes" placeholder="Response notes" maxLength={2000}
        value={notes} onChange={(e) => setNotes(e.target.value)} />
      {notes !== message.response_notes && <Button size="sm" variant="secondary" loading={save.isPending} onClick={() => save.mutate({})}>Save note</Button>}
    </div>
  );
}

function History({ leadId, onEdit, onDeleted }) {
  const [page, setPage] = useState(1);
  const [deleting, setDeleting] = useState(null);
  const history = useQuery({
    queryKey: ["outreach", leadId, page],
    queryFn: () => api.get("/outreach", { lead_id: leadId, page, page_size: 10 }),
  });
  const remove = useSave((m) => api.delete(`/outreach/${m.id}`),
    { success: "Draft deleted", onSuccess: (_, m) => { setDeleting(null); onDeleted(m.id); } });
  return (
    <section className="rounded-xl border border-line bg-surface shadow-xs">
      <h2 className="border-b border-line px-4 py-3 text-sm font-semibold sm:px-5">{leadId ? "Communication history" : "Recent drafts and outreach"}</h2>
      <Loaded query={history} rows={3}>
        {(data) => data.items.length === 0 ? (
          <EmptyState icon={MessageSquare} title="Nothing recorded yet">Saved drafts and outreach you record appear here.</EmptyState>
        ) : (
          <>
            <ul className="divide-y divide-line">
              {data.items.map((m) => (
                <li key={m.id} className="px-4 py-3 text-sm sm:px-5">
                  <div className="flex flex-wrap items-center gap-2">
                    {!leadId && <Link className="font-medium text-accent" to={`/outreach?lead=${m.lead_id}`}>{m.lead.business_name}</Link>}
                    <Badge tone={m.status === "draft" ? "warn" : "neutral"}>{m.status === "draft" ? "Draft" : "Recorded as sent by you"}</Badge>
                    <span className="text-xs text-muted">{CHANNELS[m.channel]} · {formatDateTime(m.sent_at || m.updated_at)}</span>
                    {m.status !== "draft" && <span className="text-xs text-muted">· Delivery: {m.delivery_status || "not tracked"}</span>}
                  </div>
                  <p className="mt-1 break-words whitespace-pre-wrap">{m.body}</p>
                  {m.status === "draft" ? leadId && (
                    <div className="mt-2 flex gap-2">
                      <Button size="sm" variant="secondary" icon={Pencil} onClick={() => onEdit(m)}>Open draft</Button>
                      <Button size="sm" variant="ghost" icon={Trash2} onClick={() => setDeleting(m)}>Delete</Button>
                    </div>
                  ) : <ResponseEditor key={`${m.id}-${m.updated_at}`} message={m} />}
                </li>
              ))}
            </ul>
            <Pagination page={page} pageSize={10} total={data.total} onChange={setPage} />
          </>
        )}
      </Loaded>
      {deleting && (
        <ConfirmDialog title="Delete this draft?" danger confirmLabel="Delete draft" onClose={() => setDeleting(null)}
          loading={remove.isPending} onConfirm={() => remove.mutate(deleting)}>This cannot be undone.</ConfirmDialog>
      )}
    </section>
  );
}

function Workspace({ leadId }) {
  const [draft, setDraft] = useState(null);
  const [composerKey, setComposerKey] = useState(0);
  const [scheduling, setScheduling] = useState(false);
  const lead = useQuery({ queryKey: ["lead", leadId], queryFn: () => api.get(`/leads/${leadId}`) });
  const open = (message) => { setDraft(message); setComposerKey((k) => k + 1); };
  return (
    <Loaded query={lead}>
      {(data) => (
        <div className="space-y-4">
          <LeadInfo lead={data} onSchedule={() => setScheduling(true)} />
          {data.archived_at
            ? <Notice tone="warn">This lead is deleted. Restore it from Leads to contact it.</Notice>
            : <Composer key={composerKey} lead={data} draft={draft} onDone={() => open(null)} />}
          <History leadId={leadId} onEdit={(m) => { open(m); window.scrollTo({ top: 0 }); }}
            onDeleted={(id) => draft?.id === id && open(null)} />
          {scheduling && <ScheduleDialog lead={data} onClose={() => setScheduling(false)} />}
        </div>
      )}
    </Loaded>
  );
}

export default function Outreach() {
  const [params, setParams] = useSearchParams();
  const leadId = Number(params.get("lead")) || null;
  return (
    <>
      <PageHeader title="Outreach" description="Prepare messages and keep an honest record of who you contacted." />
      <div className="grid items-start gap-4 lg:grid-cols-[18rem_minmax(0,1fr)]">
        <LeadPicker selectedId={leadId} onSelect={(id) => setParams({ lead: String(id) })} />
        {/* A new key per lead stops one business's draft appearing under another. */}
        {leadId ? <Workspace key={leadId} leadId={leadId} /> : (
          <div className="space-y-4">
            <Notice>Select a prospect to prepare a message. Messages are never sent automatically.</Notice>
            <History leadId={null} onEdit={() => {}} onDeleted={() => {}} />
          </div>
        )}
      </div>
    </>
  );
}
