import { Eye, EyeOff } from "lucide-react";
import { useState } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { Button, Field, Input, Notice } from "../components/ui";
import { useAuth } from "../context/AuthContext";

export default function Login() {
  const { status, login } = useAuth();
  const location = useLocation();
  const [form, setForm] = useState({ email: "", password: "" });
  const [errors, setErrors] = useState({});
  const [show, setShow] = useState(false);
  const [busy, setBusy] = useState(false);

  // Only return to a page inside this app.
  const from = location.state?.from?.startsWith("/") ? location.state.from : "/";
  if (status === "in") return <Navigate to={from} replace />;

  const submit = async (event) => {
    event.preventDefault();
    const found = {};
    if (!/^\S+@\S+\.\S+$/.test(form.email.trim())) found.email = "Enter a valid email address";
    if (!form.password) found.password = "Enter your password";
    setErrors(found);
    if (Object.keys(found).length) return;
    setBusy(true);
    try {
      await login(form.email.trim(), form.password);
    } catch (error) {
      setErrors({ form: error.message });
      setBusy(false);
    }
  };

  return (
    <div className="grid min-h-dvh lg:grid-cols-2">
      <div className="hidden flex-col justify-between bg-sidebar p-12 text-white lg:flex">
        <div className="flex items-center gap-3">
          <img src="/favicon.svg" alt="" className="size-10" />
          <span className="text-lg font-semibold">HazeTech Automation</span>
        </div>
        <div>
          <p className="max-w-md text-3xl leading-snug font-semibold">Find the right businesses. Follow up every time.</p>
          <p className="mt-3 max-w-md text-slate-300">Leads, outreach and client relationships in one place.</p>
        </div>
        <p className="text-sm text-slate-400">HazeTech internal platform</p>
      </div>
      <main className="flex items-center justify-center p-6">
        <form onSubmit={submit} noValidate className="w-full max-w-sm space-y-4">
          <div>
            <img src="/favicon.svg" alt="" className="mb-4 size-11 lg:hidden" />
            <h1 className="text-2xl font-semibold tracking-tight">Sign in</h1>
            <p className="mt-1 text-sm text-muted">Use your HazeTech admin account.</p>
          </div>
          {errors.form && <div role="alert"><Notice tone="danger">{errors.form}</Notice></div>}
          <Input label="Email" type="email" autoComplete="username" autoFocus value={form.email} error={errors.email}
            onChange={(e) => setForm({ ...form, email: e.target.value })} />
          <Field label="Password" error={errors.password}>
            {(aria) => (
              <div className="relative">
                <input className="input pr-11" type={show ? "text" : "password"} autoComplete="current-password" {...aria}
                  value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
                <button type="button" onClick={() => setShow(!show)} className="absolute inset-y-0 right-0 px-3 text-muted"
                  aria-label={show ? "Hide password" : "Show password"} aria-pressed={show}>
                  {show ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
                </button>
              </div>
            )}
          </Field>
          <Button type="submit" className="w-full" loading={busy}>Sign in</Button>
          <p className="text-xs text-muted">Forgot your password? Reset it from the server with the admin command in the README.</p>
        </form>
      </main>
    </div>
  );
}
