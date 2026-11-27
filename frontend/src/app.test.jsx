import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import App from "./App";
import { payloadFor } from "./components/LeadForm";
import { AuthProvider } from "./context/AuthContext";
import { ThemeProvider } from "./context/ThemeContext";
import { ToastProvider } from "./context/ToastContext";
import { api, query } from "./lib/api";
import { addDays, formatDate, lagosInputToIso, lagosToday } from "./lib/format";

const reply = (status, body) => Promise.resolve(new Response(JSON.stringify(body), { status }));

beforeEach(() => {
  window.matchMedia = () => ({ matches: false, addEventListener() {}, removeEventListener() {} });
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function open(path) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <ThemeProvider><ToastProvider><AuthProvider>
        <MemoryRouter initialEntries={[path]}><App /></MemoryRouter>
      </AuthProvider></ToastProvider></ThemeProvider>
    </QueryClientProvider>,
  );
}

const signedOutServer = () => vi.fn((url) => (url.endsWith("/auth/login")
  ? reply(401, { detail: "Incorrect email or password" })
  : reply(401, { detail: "Please sign in" })));

test("a signed-out visitor to a protected page gets the login form", async () => {
  vi.stubGlobal("fetch", signedOutServer());
  open("/leads");
  expect(await screen.findByRole("heading", { name: "Sign in" })).toBeTruthy();
  expect(screen.queryByRole("heading", { name: "Leads" })).toBeNull();
});

test("the password can be shown and hidden", async () => {
  vi.stubGlobal("fetch", signedOutServer());
  open("/login");
  const input = await screen.findByLabelText("Password");
  expect(input.type).toBe("password");
  fireEvent.click(screen.getByRole("button", { name: "Show password" }));
  expect(input.type).toBe("text");
  fireEvent.click(screen.getByRole("button", { name: "Hide password" }));
  expect(input.type).toBe("password");
});

test("login validates first, then shows the server's message", async () => {
  const fetch = signedOutServer();
  vi.stubGlobal("fetch", fetch);
  open("/login");
  fireEvent.click(await screen.findByRole("button", { name: "Sign in" }));
  expect(screen.getByText("Enter a valid email address")).toBeTruthy();
  expect(screen.getByText("Enter your password")).toBeTruthy();
  expect(fetch).toHaveBeenCalledTimes(1); // only the session check

  fireEvent.change(screen.getByLabelText("Email"), { target: { value: "a@b.com" } });
  fireEvent.change(screen.getByLabelText("Password"), { target: { value: "wrong" } });
  fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
  expect(await screen.findByText("Incorrect email or password")).toBeTruthy();
});

test("every request sends the session cookie", async () => {
  const fetch = vi.fn(() => reply(200, {}));
  vi.stubGlobal("fetch", fetch);
  await api.post("/leads", { business_name: "A" });
  expect(fetch.mock.calls[0][1].credentials).toBe("include");
});

test("an unreachable server gives a clear message", async () => {
  vi.stubGlobal("fetch", vi.fn(() => Promise.reject(new TypeError("failed"))));
  await expect(api.get("/leads")).rejects.toThrow("Cannot reach the server");
});

test("a server outage is not treated as being signed out", async () => {
  vi.stubGlobal("fetch", vi.fn(() => Promise.reject(new TypeError("failed"))));
  open("/");
  await waitFor(() => expect(screen.getByText(/Cannot reach the server/)).toBeTruthy());
  expect(screen.queryByRole("heading", { name: "Sign in" })).toBeNull();
});

test("empty filters are left out of the address, but false is kept", () => {
  expect(query({ search: "", status: "new", archived: false, page: undefined })).toBe("?status=new&archived=false");
});

test("editing a lead sends only what changed", () => {
  const lead = { business_name: "A", city: "Enugu", next_follow_up_date: null, do_not_contact: false };
  const form = { business_name: "A", city: "Lagos", next_follow_up_date: "", do_not_contact: true };
  expect(payloadFor(form, lead)).toEqual({ city: "Lagos", do_not_contact: true });
});

test("dates follow Nigerian time", () => {
  expect(lagosToday(new Date("2026-11-30T23:30:00Z"))).toBe("2026-12-01");
  expect(formatDate("2026-12-01")).toBe("1 Dec 2026");
  expect(addDays("2026-12-31", 1)).toBe("2027-01-01");
  expect(lagosInputToIso("2026-11-27T09:00")).toBe("2026-11-27T09:00:00+01:00");
});
