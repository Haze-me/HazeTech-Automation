import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Badge, Button, Card, Input, Loaded, Notice, PageHeader, Select, Tabs, Textarea } from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import { api } from "../lib/api";
import { useSave } from "../lib/hooks";

function useForm(initial) {
  const [form, setForm] = useState(initial);
  const bind = (name) => ({ value: form[name], onChange: (e) => setForm((f) => ({ ...f, [name]: e.target.value })) });
  return [form, bind, setForm];
}

function Form({ onSubmit, saving, label = "Save changes", children }) {
  return (
    <form className="max-w-2xl space-y-4" onSubmit={(e) => { e.preventDefault(); onSubmit(); }}>
      {children}
      <Button type="submit" loading={saving}>{label}</Button>
    </form>
  );
}

function Profile() {
  const { user, setUser } = useAuth();
  const [form, bind, setForm] = useForm({ full_name: user.full_name, email: user.email, current_password: "" });
  const save = useSave(() => api.put("/auth/profile", form),
    { success: "Profile saved", onSuccess: (u) => { setUser(u); setForm((f) => ({ ...f, email: u.email, current_password: "" })); } });
  return (
    <Card title="Profile">
      <Form onSubmit={save.mutate} saving={save.isPending}>
        <Input label="Full name" required maxLength={120} {...bind("full_name")} />
        <Input label="Email (used to sign in)" type="email" required {...bind("email")} />
        {form.email.trim().toLowerCase() !== user.email &&
          <Input label="Current password" type="password" autoComplete="current-password" required hint="Needed to change your email." {...bind("current_password")} />}
      </Form>
    </Card>
  );
}

function Password() {
  const empty = { current_password: "", new_password: "", confirm: "" };
  const [form, bind, setForm] = useForm(empty);
  const [error, setError] = useState("");
  const save = useSave(() => api.post("/auth/password", { current_password: form.current_password, new_password: form.new_password }),
    { success: "Password changed. Other devices were signed out.", onSuccess: () => setForm(empty) });
  const submit = () => {
    const problem = form.new_password !== form.confirm ? "The new passwords do not match" : "";
    setError(problem);
    if (!problem) save.mutate();
  };
  return (
    <Card title="Change password">
      <Form onSubmit={submit} saving={save.isPending} label="Change password">
        <Input label="Current password" type="password" autoComplete="current-password" required {...bind("current_password")} />
        <Input label="New password" type="password" autoComplete="new-password" required minLength={10} maxLength={200} hint="At least 10 characters." {...bind("new_password")} />
        <Input label="Repeat new password" type="password" autoComplete="new-password" required error={error} {...bind("confirm")} />
      </Form>
    </Card>
  );
}

function BusinessForm({ data }) {
  const [form, bind] = useForm(data);
  const save = useSave(() => api.put("/settings/business", form), { success: "Business profile saved" });
  return (
    <Form onSubmit={save.mutate} saving={save.isPending}>
      <div className="grid gap-4 sm:grid-cols-2">
        <Input label="Business name" required maxLength={200} {...bind("business_name")} />
        <Input label="Sender name" maxLength={120} hint="Used in suggested messages." {...bind("sender_name")} />
        <Input label="Business email" type="email" {...bind("email")} />
        <Input label="Business phone" type="tel" {...bind("phone")} />
        <Input label="Website" {...bind("website")} />
        <Input label="Address" maxLength={500} {...bind("address")} />
      </div>
      <Textarea label="About the business" maxLength={2000} rows={3} {...bind("description")} />
      <Textarea label="My message template" maxLength={4000} rows={7} {...bind("message_template")}
        hint="You can use {greeting_name}, {contact_person}, {business_name}, {industry}, {city}, {sender_name} and {my_business}. {greeting_name} becomes “there” when no contact person is saved." />
    </Form>
  );
}

function Business() {
  const business = useQuery({ queryKey: ["business"], queryFn: () => api.get("/settings/business"), refetchOnWindowFocus: false });
  return <Card title="HazeTech business profile"><Loaded query={business}>{(data) => <BusinessForm data={data} />}</Loaded></Card>;
}

function Integration({ title, data, children }) {
  return (
    <Card title={title} action={<Badge tone="warn">Not active</Badge>}>
      <div className="space-y-3 text-sm">
        <p className="text-muted">{children}</p>
        <ul className="divide-y divide-line rounded-lg border border-line">
          {Object.entries(data.variables).map(([name, set]) => (
            <li key={name} className="flex flex-wrap justify-between gap-2 px-3 py-2"><code className="text-xs">{name}</code>
              <Badge tone={set ? "accent" : "neutral"}>{set ? "Set on server" : "Not set"}</Badge></li>
          ))}
        </ul>
      </div>
    </Card>
  );
}

function Integrations() {
  const status = useQuery({ queryKey: ["integrations"], queryFn: () => api.get("/settings/integrations") });
  return (
    <Loaded query={status}>
      {(data) => (
        <div className="max-w-2xl space-y-4">
          <Notice>Keys are set only in the backend&apos;s environment file, never in this browser. Setting them does not switch an integration on; that is a later development stage.</Notice>
          <Integration title="WhatsApp Cloud API" data={data.whatsapp}>
            Needs a Meta business account, a registered number, approved message templates, opt-in from recipients, and the sending and webhook code, which is not built yet.
          </Integration>
          <Integration title="AI assistance" data={data.ai}>
            Planned for qualifying prospects, drafting messages and sorting replies. No AI provider has been chosen and nothing is sent to one.
          </Integration>
        </div>
      )}
    </Loaded>
  );
}

function Preferences() {
  const { user, setUser } = useAuth();
  const { theme, setTheme } = useTheme();
  const [pageSize, setPageSize] = useState(user.preferences?.page_size || 20);
  const save = useSave((values) => api.put("/auth/preferences", values),
    { success: "Preferences saved", onSuccess: (u) => { setUser(u); setTheme(u.preferences.theme); } });
  const [choice, setChoice] = useState(theme);
  return (
    <Card title="Application preferences">
      <Form onSubmit={() => save.mutate({ theme: choice, page_size: Number(pageSize) })} saving={save.isPending}>
        <Select label="Appearance" value={choice} onChange={(e) => setChoice(e.target.value)} options={{ system: "Match my device", light: "Light", dark: "Dark" }} />
        <Select label="Leads per page" value={pageSize} onChange={(e) => setPageSize(e.target.value)} options={{ 10: "10", 20: "20", 50: "50", 100: "100" }} />
        <p className="text-sm text-muted">Dates and “due today” always use Nigerian time (Africa/Lagos).</p>
      </Form>
    </Card>
  );
}

const TABS = {
  profile: ["Profile", Profile], password: ["Password", Password], business: ["Business", Business],
  integrations: ["Integrations", Integrations], preferences: ["Preferences", Preferences],
};

export default function Settings() {
  const [params, setParams] = useSearchParams();
  const tab = TABS[params.get("tab")] ? params.get("tab") : "profile";
  const Current = TABS[tab][1];
  return (
    <>
      <PageHeader title="Settings" />
      <Tabs label="Settings sections" value={tab} onChange={(key) => setParams({ tab: key })}
        tabs={Object.entries(TABS).map(([key, [text]]) => [key, text])} />
      <Current />
    </>
  );
}
