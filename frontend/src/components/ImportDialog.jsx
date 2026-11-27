import { useState } from "react";
import { useToast } from "../context/ToastContext";
import { api, query } from "../lib/api";
import { useSave } from "../lib/hooks";
import { Button, Modal, Notice } from "./ui";

export default function ImportDialog({ onClose }) {
  const toast = useToast();
  const [file, setFile] = useState(null);
  const [includePossible, setIncludePossible] = useState(false);
  const [preview, setPreview] = useState(null);
  const [result, setResult] = useState(null);

  const run = useSave(
    ({ dryRun }) => {
      const form = new FormData();
      form.append("file", file);
      return api.upload(`/leads/import${query({ dry_run: dryRun, include_possible: includePossible })}`, form);
    },
    { onSuccess: (data) => (data.dry_run ? setPreview(data) : setResult(data)) },
  );

  const report = result || preview;
  return (
    <Modal title="Import leads from CSV" onClose={onClose} wide>
      <div className="space-y-4 text-sm">
        {!result && (
          <>
            <p className="text-muted">
              Use a CSV UTF-8 file with a <code>business_name</code> column. Up to 2,000 rows.{" "}
              <button type="button" className="font-medium text-accent underline"
                onClick={() => api.download("/leads/import/template", {}, "hazetech-leads-template.csv").catch((e) => toast.error(e.message))}>
                Download template
              </button>
            </p>
            <input type="file" accept=".csv,text/csv" aria-label="CSV file" className="input"
              onChange={(e) => { setFile(e.target.files[0] || null); setPreview(null); }} />
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={includePossible}
                onChange={(e) => { setIncludePossible(e.target.checked); setPreview(null); }} />
              Also import possible duplicates (same website, or same name and city)
            </label>
          </>
        )}

        {report && (
          <Notice tone={result ? "accent" : "info"}
            title={result ? `Imported ${result.created} lead(s)` : `Preview: ${preview.created} of ${preview.total_rows} row(s) will be imported`}>
            {report.skipped.length > 0 ? `${report.skipped.length} row(s) ${result ? "were" : "will be"} skipped.` : "No rows are skipped."}
          </Notice>
        )}
        {report?.skipped.length > 0 && (
          <div className="max-h-60 overflow-auto rounded-lg border border-line">
            <table className="w-full text-left">
              <thead className="sticky top-0 bg-subtle text-xs text-muted"><tr><th className="p-2">Row</th><th className="p-2">Business</th><th className="p-2">Why it is skipped</th></tr></thead>
              <tbody>
                {report.skipped.map((s) => (
                  <tr key={s.row} className="border-t border-line"><td className="p-2">{s.row}</td><td className="p-2">{s.business_name || "—"}</td><td className="p-2">{s.reason}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>{result ? "Done" : "Cancel"}</Button>
          {!result && !preview && <Button disabled={!file} loading={run.isPending} onClick={() => run.mutate({ dryRun: true })}>Preview</Button>}
          {!result && preview && (
            <Button disabled={!preview.created} loading={run.isPending} onClick={() => run.mutate({ dryRun: false })}>Import {preview.created} lead(s)</Button>
          )}
        </div>
      </div>
    </Modal>
  );
}
