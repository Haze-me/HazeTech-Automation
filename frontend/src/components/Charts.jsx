import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { formatMonth } from "../lib/format";
import { EmptyState } from "./ui";

const tooltip = {
  contentStyle: { background: "var(--surface)", border: "1px solid var(--line)", borderRadius: 8, fontSize: 12, color: "var(--ink)" },
  cursor: { fill: "var(--subtle)" },
};
const tick = { fill: "var(--muted)", fontSize: 12 };

// series: [[dataKey, label], ...] with at most two entries.
export function MonthlyChart({ data, series, label }) {
  const empty = data.every((row) => series.every(([key]) => !row[key]));
  if (empty) return <EmptyState title="No activity yet">This chart fills in from your saved records.</EmptyState>;
  const rows = data.map((row) => ({ ...row, label: formatMonth(row.month) }));
  return (
    <figure>
      <div className="h-64" aria-hidden="true">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={rows} margin={{ left: -24, right: 4, top: 4 }}>
            <CartesianGrid stroke="var(--line)" vertical={false} />
            <XAxis dataKey="label" tick={tick} tickLine={false} axisLine={false} />
            <YAxis allowDecimals={false} tick={tick} tickLine={false} axisLine={false} />
            <Tooltip {...tooltip} />
            <Legend iconType="circle" wrapperStyle={{ fontSize: 12 }} />
            {series.map(([key, name], i) => <Bar key={key} dataKey={key} name={name} fill={`var(--chart-${i + 1})`} radius={[4, 4, 0, 0]} isAnimationActive={false} />)}
          </BarChart>
        </ResponsiveContainer>
      </div>
      {/* The same numbers for screen readers. */}
      <figcaption className="sr-only">
        {label}. {rows.map((r) => `${r.label}: ${series.map(([key, name]) => `${r[key]} ${name}`).join(", ")}`).join("; ")}
      </figcaption>
    </figure>
  );
}

// A plain list with bars: long place and industry names stay readable on phones.
export function BreakdownList({ data }) {
  if (!data.length) return <EmptyState title="No leads yet" />;
  const max = Math.max(...data.map((d) => d.count));
  return (
    <ul className="space-y-3 text-sm">
      {data.map((row) => (
        <li key={row.name}>
          <div className="mb-1 flex justify-between gap-2"><span>{row.name}</span><span className="font-medium tabular-nums">{row.count}</span></div>
          <div className="h-2 rounded-full bg-subtle" aria-hidden="true">
            <div className="h-2 rounded-full" style={{ width: `${(row.count / max) * 100}%`, background: "var(--chart-1)" }} />
          </div>
        </li>
      ))}
    </ul>
  );
}
