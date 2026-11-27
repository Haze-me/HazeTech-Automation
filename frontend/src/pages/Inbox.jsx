import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { ArrowLeft, MessagesSquare, Search, Send } from "lucide-react";
import { useState } from "react";
import { Badge, Button, EmptyState, Loaded, Notice, Options, PageHeader } from "../components/ui";
import { api } from "../lib/api";
import { formatDateTime } from "../lib/format";
import { useDebounced } from "../lib/hooks";

const STATUS = { open: "Open", pending: "Pending", closed: "Closed" };

function Thread({ id, onBack }) {
  const conversation = useQuery({ queryKey: ["conversation", id], queryFn: () => api.get(`/conversations/${id}`) });
  return (
    <Loaded query={conversation}>
      {(c) => (
        <div className="flex h-full flex-col">
          <header className="flex items-center gap-3 border-b border-line p-3">
            <button type="button" onClick={onBack} className="md:hidden" aria-label="Back to conversations"><ArrowLeft className="size-5" /></button>
            <div className="flex-1"><p className="font-medium">{c.contact_name || "Unknown contact"}</p><p className="text-xs text-muted">+{c.phone}</p></div>
            <Badge>{STATUS[c.status]}</Badge>
          </header>
          <ul className="flex-1 space-y-2 overflow-y-auto p-4">
            {c.messages.map((m) => (
              <li key={m.id} className={`w-fit max-w-[85%] rounded-xl px-3 py-2 text-sm ${m.direction === "outbound" ? "ml-auto bg-accent-soft" : "bg-subtle"}`}>
                <p className="whitespace-pre-wrap">{m.body}</p>
                <p className="mt-1 text-xs text-muted">{formatDateTime(m.sent_at)}</p>
              </li>
            ))}
          </ul>
        </div>
      )}
    </Loaded>
  );
}

export default function Inbox() {
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [selected, setSelected] = useState(null);
  const term = useDebounced(search);
  const list = useQuery({
    queryKey: ["conversations", term, status],
    queryFn: () => api.get("/conversations", { search: term, status }),
    placeholderData: keepPreviousData,
  });
  const connected = list.data?.connected === true;

  return (
    <>
      <PageHeader title="WhatsApp Inbox" description="Conversations from the official WhatsApp Cloud API.">
        {!connected && <Badge tone="warn">Not connected</Badge>}
      </PageHeader>
      {!connected && (
        <div className="mb-4">
          <Notice tone="warn" title="Awaiting official WhatsApp Cloud API integration">
            Messages cannot be received or sent here yet. WhatsApp messages you send from your phone do not appear here.
          </Notice>
        </div>
      )}
      <div className="grid min-h-[28rem] overflow-hidden rounded-xl border border-line bg-surface md:grid-cols-[20rem_minmax(0,1fr)]">
        <div className={`border-line md:border-r ${selected ? "hidden md:block" : ""}`}>
          <div className="space-y-2 border-b border-line p-3">
            <div className="relative">
              <Search className="absolute top-3 left-3 size-4 text-muted" aria-hidden="true" />
              <input className="input pl-9!" type="search" aria-label="Search conversations" placeholder="Search name or number"
                value={search} onChange={(e) => setSearch(e.target.value)} />
            </div>
            <select className="input" aria-label="Conversation status" value={status} onChange={(e) => setStatus(e.target.value)}>
              <Options options={STATUS} placeholder="All conversations" />
            </select>
          </div>
          <Loaded query={list} rows={4}>
            {(data) => data.items.length === 0 ? (
              <EmptyState icon={MessagesSquare} title={term || status ? "No matches" : "No conversations"}>
                {!term && !status && "They will appear once the integration is connected."}
              </EmptyState>
            ) : (
              <ul className="divide-y divide-line">
                {data.items.map((c) => (
                  <li key={c.id}>
                    <button type="button" onClick={() => setSelected(c.id)} className={`w-full p-3 text-left text-sm ${selected === c.id ? "bg-accent-soft" : "hover:bg-subtle"}`}>
                      <span className="flex justify-between gap-2"><span className="truncate font-medium">{c.contact_name || `+${c.phone}`}</span>{c.unread_count > 0 && <Badge tone="accent">{c.unread_count}</Badge>}</span>
                      <span className="block text-xs text-muted">+{c.phone}</span>
                      <span className="block truncate text-muted">{c.last_message_preview}</span>
                      <span className="flex justify-between text-xs text-muted"><span>{formatDateTime(c.last_message_at)}</span><span>{STATUS[c.status]}</span></span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </Loaded>
        </div>
        <div className={`flex min-w-0 flex-col ${selected ? "" : "hidden md:flex"}`}>
          <div className="min-h-0 flex-1">
            {selected ? <Thread id={selected} onBack={() => setSelected(null)} />
              : <EmptyState icon={MessagesSquare} title="No conversation selected">Message history will show here.</EmptyState>}
          </div>
          <div className="border-t border-line p-3">
            <div className="flex gap-2">
              <input className="input" aria-label="Reply" disabled placeholder="Replies are unavailable until WhatsApp is connected" />
              <Button icon={Send} disabled>Send</Button>
            </div>
          </div>
        </div>
      </div>
    </>
  );
}
