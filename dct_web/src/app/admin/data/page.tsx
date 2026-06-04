"use client";
import { useEffect, useState, useRef } from "react";
import api from "@/lib/api";

interface ExportJob { id: string; format: string; status: string; file_url: string; row_count: number; error_message?: string; created_at: string; }

export default function DataManagementPage() {
  const [exports, setExports] = useState<ExportJob[]>([]);
  const [exportForm, setExportForm] = useState({ format: "xlsx", date_from: "", date_to: "" });
  const [importing, setImporting] = useState(false);
  const [importResult, setImportResult] = useState<{ imported?: number; errors?: unknown[] } | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  const load = () => api.get("/admin/exports/").then((r) => setExports(r.data.results || r.data));
  useEffect(() => { load(); }, []);

  const requestExport = async () => {
    await api.post("/admin/exports/request/", exportForm);
    load();
    // Poll every 3s until no exports are pending/processing (max 30s)
    let attempts = 0;
    const poll = setInterval(async () => {
      attempts++;
      const r = await api.get("/admin/exports/");
      const jobs: ExportJob[] = r.data.results || r.data;
      setExports(jobs);
      const stillRunning = jobs.some((j) => j.status === "pending" || j.status === "processing");
      if (!stillRunning || attempts >= 10) clearInterval(poll);
    }, 3000);
  };

  const handleImport = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setImporting(true); setImportResult(null);
    const fd = new FormData();
    fd.append("file", file);
    try {
      const { data } = await api.post("/admin/imports/", fd, { headers: { "Content-Type": "multipart/form-data" } });
      setImportResult(data);
    } catch (err: unknown) {
      const errData = (err as { response?: { data?: unknown } })?.response?.data;
      setImportResult({ errors: [errData] });
    } finally { setImporting(false); }
  };

  const statusBadge = (s: string) => {
    const c: Record<string, string> = { pending: "bg-gray-100 text-gray-700", processing: "bg-blue-100 text-blue-700", ready: "bg-green-100 text-green-700", failed: "bg-red-100 text-red-700", expired: "bg-yellow-100 text-yellow-700" };
    return <span className={`px-2 py-1 rounded-full text-xs ${c[s] || ""}`}>{s}</span>;
  };

  return (
    <div className="space-y-6">
      <h2 className="text-2xl font-bold">Data Management</h2>
      <div className="grid grid-cols-2 gap-6">
        <div className="bg-white rounded-xl shadow p-6">
          <h3 className="font-semibold mb-4">Export Data</h3>
          <div className="space-y-3">
            <select className="w-full border rounded-lg px-3 py-2 text-sm" value={exportForm.format} onChange={(e) => setExportForm({ ...exportForm, format: e.target.value })}>
              {["xlsx", "csv", "json"].map((f) => <option key={f} value={f}>{f.toUpperCase()}</option>)}
            </select>
            <input type="date" className="w-full border rounded-lg px-3 py-2 text-sm" value={exportForm.date_from} onChange={(e) => setExportForm({ ...exportForm, date_from: e.target.value })} placeholder="From date" />
            <input type="date" className="w-full border rounded-lg px-3 py-2 text-sm" value={exportForm.date_to} onChange={(e) => setExportForm({ ...exportForm, date_to: e.target.value })} placeholder="To date" />
            <button onClick={requestExport} className="w-full bg-blue-600 text-white rounded-lg py-2 text-sm hover:bg-blue-700">Request Export</button>
          </div>
        </div>
        <div className="bg-white rounded-xl shadow p-6">
          <h3 className="font-semibold mb-4">Import Data (CSV)</h3>
          <input ref={fileRef} type="file" accept=".csv" className="hidden" onChange={handleImport} />
          <button onClick={() => fileRef.current?.click()} disabled={importing} className="w-full border-2 border-dashed border-gray-300 rounded-lg py-8 text-sm text-gray-500 hover:border-blue-400 hover:text-blue-600 disabled:opacity-50">
            {importing ? "Importing..." : "Click to upload CSV file"}
          </button>
          {importResult && (
            <div className={`mt-3 p-3 rounded-lg text-sm ${importResult.errors ? "bg-red-50 text-red-700" : "bg-green-50 text-green-700"}`}>
              {importResult.imported !== undefined ? `✓ Imported ${importResult.imported} rows` : `✗ Import failed`}
            </div>
          )}
        </div>
      </div>
      <div className="bg-white rounded-xl shadow overflow-hidden">
        <h3 className="font-semibold px-4 py-3 border-b">Export History</h3>
        <table className="w-full text-sm">
          <thead className="bg-gray-50 border-b">
            <tr>{["Format", "Status", "Rows", "Created", "Download"].map((h) => <th key={h} className="px-4 py-3 text-left font-medium text-gray-600">{h}</th>)}</tr>
          </thead>
          <tbody className="divide-y">
            {exports.map((e) => (
              <tr key={e.id} className="hover:bg-gray-50">
                <td className="px-4 py-3 uppercase font-medium">{e.format}</td>
                <td className="px-4 py-3">
                  {statusBadge(e.status)}
                  {e.status === "failed" && e.error_message && (
                    <p className="text-xs text-red-600 mt-1 max-w-xs break-words">{e.error_message}</p>
                  )}
                </td>
                <td className="px-4 py-3">{e.row_count}</td>
                <td className="px-4 py-3 text-gray-500">{new Date(e.created_at).toLocaleDateString()}</td>
                <td className="px-4 py-3">
                  {e.status === "ready" && e.file_url && (
                    <a
                      href={e.file_url.startsWith("http") ? e.file_url : `https://dcts.nodestech.cloud${e.file_url}`}
                      target="_blank"
                      rel="noreferrer"
                      className="text-blue-600 hover:underline text-xs"
                    >
                      Download
                    </a>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
