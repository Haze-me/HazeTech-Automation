import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../lib/api";
import { CONSENT_STATUS, LEAD_STATUS, NIGERIAN_STATES, WEBSITE_STATUS } from "../lib/constants";
import { lagosToday } from "../lib/format";
import { useSave } from "../lib/hooks";
import { Button, Input, Modal, Notice, Select, Textarea } from "./ui";

const EMPTY = {
  business_name: "", industry: "", contact_person: "", phone: "", whatsapp: "", email: "", city: "", state: "",
  address: "", website_url: "", social_url: "", source: "", website_status: "not_verified", status: "new", notes: "",
  consent_status: "unknown", consent_source: "", do_not_contact: false, next_follow_up_date: "",
};

function initial(lead) {
  if (!lead) return EMPTY;
  return Object.fromEntries(Object.keys(EMPTY).map((key) => [key, lead[key] ?? EMPTY[key]]));
}

// When editing, only changed fields are sent, so untouched data cannot be overwritten.
export function payloadFor(form, lead) {
  const base = initial(lead);
  const entries = Object.entries(form).filter(([key, value]) => !lead || value !== base[key]);
  const body = Object.fromEntries(entries);
  if (!body.next_follow_up_date) delete body.next_follow_up_date;
  return body;
}

function Section({ title, children }) {
  return (
    <fieldset>
      <legend className="mb-2 text-xs font-semibold tracking-wide text-muted uppercase">{title}</legend>
      <div className="grid gap-3 sm:grid-cols-2">{children}</div>
    </fieldset>
  );
}

export default function LeadForm({ lead, onClose }) {
  const [form, setForm] = useState(() => initial(lead));
  const [errors, setErrors] = useState({});
  const [problem, setProblem] = useState(null);
  const options = useQuery({ queryKey: ["lead-options"], queryFn: () => api.get("/leads/options") });

  const save = useSave(
    (extra) => {
      const body = { ...payloadFor(form, lead), ...extra };
      return lead ? api.patch(`/leads/${lead.id}`, body) : api.post("/leads", body);
    },
    {
      success: lead ? "Lead updated" : "Lead added",
      onSuccess: onClose,
      onError: (error) => {
        setProblem(error);
        setErrors(Object.fromEntries((error.data.errors || []).map((e) => [e.field, e.message])));
      },
    },
  );

  const submit = (event) => {
    event.preventDefault();
    if (!form.business_name.trim()) {
      setErrors({ business_name: "Business name is required" });
      return;
    }
    setErrors({});
    setProblem(null);
    save.mutate({});
  };

  const bind = (name) => ({
    value: form[name],
    error: errors[name],
    onChange: (e) => {
      setForm((f) => ({ ...f, [name]: e.target.value }));
      setProblem(null);
    },
  });

  return (
    <Modal title={lead ? "Edit lead" : "Add lead"} onClose={onClose} wide>
      <form onSubmit={submit} noValidate className="space-y-6">
        <Section title="Business">
          <Input label="Business name *" maxLength={200} autoFocus {...bind("business_name")} />
          <Input label="Industry" list="industries" maxLength={100} {...bind("industry")} />
          <Input label="Contact person" maxLength={120} {...bind("contact_person")} />
          <Input label="Lead source" list="sources" maxLength={100} placeholder="e.g. Referral" {...bind("source")} />
        </Section>
        <Section title="Contact">
          <Input label="Phone number" type="tel" placeholder="0803 123 4567" {...bind("phone")} />
          <Input label="WhatsApp number" type="tel" {...bind("whatsapp")} />
          <Input label="Email" type="email" {...bind("email")} />
          <Input label="City" maxLength={100} {...bind("city")} />
          <Input label="State" list="states" maxLength={100} {...bind("state")} />
          <Input label="Business address" maxLength={500} {...bind("address")} />
        </Section>
        <Section title="Online presence">
          <Select label="Website status" options={WEBSITE_STATUS} {...bind("website_status")} />
          <Input label="Website URL" inputMode="url" {...bind("website_url")} />
          <Input label="Social media URL" inputMode="url" className="sm:col-span-2" {...bind("social_url")} />
        </Section>
        <Section title="Pipeline">
          <Select label="Lead status" options={LEAD_STATUS} {...bind("status")} />
          <Input label="Next follow-up date" type="date" min={lagosToday()} {...bind("next_follow_up_date")}
            hint={lead?.next_follow_up_date ? "Changing this moves the earliest follow-up. Cancel it on the Follow-ups page." : undefined} />
          <Textarea label="Notes" className="sm:col-span-2" maxLength={5000} rows={3} {...bind("notes")} />
        </Section>
        <Section title="Messaging consent">
          <Select label="Consent" options={CONSENT_STATUS} {...bind("consent_status")} />
          <Input label="How they opted in or out" maxLength={200} placeholder="e.g. Asked us on a call, 3 Nov" {...bind("consent_source")} />
          <label className="flex items-center gap-2 text-sm sm:col-span-2">
            <input type="checkbox" className="size-4 accent-[var(--accent)]" checked={form.do_not_contact}
              onChange={(e) => setForm({ ...form, do_not_contact: e.target.checked })} />
            Do not contact this business
          </label>
        </Section>

        {problem && (
          <div role="alert">
            <Notice tone={problem.data.code === "possible_duplicate" ? "warn" : "danger"} title={problem.message}>
              {problem.data.matches?.map((m) => (
                <p key={m.id}>{m.business_name}{m.city && `, ${m.city}`}: same {m.reasons.join(", ")}
                  {m.archived && " (deleted; restore it from the Deleted view)"}</p>
              ))}
              {problem.data.code === "possible_duplicate" && (
                <Button variant="secondary" size="sm" className="mt-2" loading={save.isPending}
                  onClick={() => save.mutate({ allow_possible_duplicate: true })}>It is a different business, save anyway</Button>
              )}
            </Notice>
          </div>
        )}

        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" loading={save.isPending}>{lead ? "Save changes" : "Add lead"}</Button>
        </div>
        <datalist id="industries">{options.data?.industries.map((v) => <option key={v} value={v} />)}</datalist>
        <datalist id="sources">{options.data?.sources.map((v) => <option key={v} value={v} />)}</datalist>
        <datalist id="states">{NIGERIAN_STATES.map((v) => <option key={v} value={v} />)}</datalist>
      </form>
    </Modal>
  );
}
