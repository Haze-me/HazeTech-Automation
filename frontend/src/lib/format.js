// All dates are shown in Nigerian time, matching how the backend counts "today".
const TZ = "Africa/Lagos";

const dayFormat = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
const stampFormat = new Intl.DateTimeFormat("en-GB", {
  day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", timeZone: TZ,
});
const monthFormat = new Intl.DateTimeFormat("en-GB", { month: "short", year: "2-digit", timeZone: "UTC" });

// A plain date such as "2026-11-27" has no time zone, so it must not be shifted.
export const formatDate = (value) => (value ? dayFormat.format(new Date(`${value}T00:00:00Z`)) : "—");
export const formatDateTime = (value) => (value ? stampFormat.format(new Date(value)) : "—");
// "Dec ’25": the apostrophe stops it reading as 25 December.
export const formatMonth = (value) => monthFormat.format(new Date(`${value}-01T00:00:00Z`)).replace(" ", " ’");

export function lagosToday(now = new Date()) {
  return new Intl.DateTimeFormat("en-CA", { timeZone: TZ }).format(now);
}

export function addDays(isoDate, days) {
  const date = new Date(`${isoDate}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}

// Nigeria has no daylight saving, so its offset is always +01:00.
export const lagosInputToIso = (value) => (value ? `${value}:00+01:00` : null);
