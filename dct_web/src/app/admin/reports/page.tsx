"use client";
import { useEffect, useRef, useState } from "react";
import api from "@/lib/api";

interface Report {
  id: string;
  title: string;
  report_type: string;
  is_generated: boolean;
  generated_at: string;
  content: string;
  created_at: string;
}

export default function ReportsPage() {
  const [reports, setReports] = useState<Report[]>([]);
  const [form, setForm] = useState({ title: "", report_type: "summary", filters: {} });
  const [selected, setSelected] = useState<Report | null>(null);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState("");
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const load = async () => {
    const r = await api.get("/admin/reports/");
    const list: Report[] = r.data.results || r.data;
    setReports(list);
    return list;
  };

  useEffect(() => {
    load();
    return () => { if (pollRef.current) clearInterval(pollRef.current); };
  }, []);

  /** Start polling every 5 s until all pending reports are done */
  const startPolling = () => {
    if (pollRef.current) return;
    pollRef.current = setInterval(async () => {
      const list = await load();
      const anyPending = list.some((r) => !r.is_generated);
      if (!anyPending) {
        clearInterval(pollRef.current!);
        pollRef.current = null;
      }
    }, 5000);
  };

  const generate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setGenerating(true);
    try {
      const { data } = await api.post("/admin/reports/generate/", form);
      if (data.detail) {
        setError(data.detail);
      } else {
        await load();
        startPolling(); // auto-refresh until done
      }
    } catch {
      setError("Report generation failed. Check that your Grok API key is configured.");
    } finally {
      setGenerating(false);
    }
  };

  /** Download report as a .txt file */
  const downloadTxt = (report: Report) => {
    const blob = new Blob([report.content], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${report.title.replace(/\s+/g, "_")}_${report.id.slice(0, 8)}.txt`;
    a.click();
    URL.revokeObjectURL(url);
  };

  /** Download report as a .md (Markdown) file */
  const downloadMd = (report: Report) => {
    const header = `# ${report.title}\n\n**Type:** ${report.report_type}  \n**Generated:** ${new Date(report.generated_at).toLocaleString()}\n\n---\n\n`;
    const blob = new Blob([header + report.content], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${report.title.replace(/\s+/g, "_")}_${report.id.slice(0, 8)}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const statusBadge = (r: Report) => {
    if (r.is_generated)
      return <span className="px-2 py-1 rounded-full text-xs bg-green-100 text-green-700">✓ Complete</span>;
    return (
      <span className="flex items-center gap-1 px-2 py-1 rounded-full text-xs bg-yellow-100 text-yellow-700">
        <span className="animate-spin inline-block w-3 h-3 border-2 border-yellow-500 border-t-transparent rounded-full" />
        Processing…
      </span>
    );
  };

  return (
    <div className="space-y-6">
      <h2 className="text-2xl font-bold">AI Reports</h2>

      {/* Generate form */}
      <div className="bg-white rounded-xl shadow p-6">
        <h3 className="font-semibold mb-1">Generate New Report</h3>
        <p className="text-xs text-gray-500 mb-4">
          Grok AI analyses your accepted submissions and writes a structured report. Typically takes 5–30 seconds depending on data volume.
        </p>
        <form onSubmit={generate} className="flex gap-3 items-end flex-wrap">
          <div>
            <label className="block text-xs text-gray-500 mb-1">Title</label>
            <input
              required
              className="border rounded-lg px-3 py-2 text-sm w-48"
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
              placeholder="e.g. May Field Summary"
            />
          </div>
          <div>
            <label className="block text-xs text-gray-500 mb-1">Type</label>
            <select
              className="border rounded-lg px-3 py-2 text-sm"
              value={form.report_type}
              onChange={(e) => setForm({ ...form, report_type: e.target.value })}
            >
              <option value="summary">Summary — narrative overview</option>
              <option value="analytics">Analytics — stats & trends</option>
              <option value="custom">Custom — free-form</option>
            </select>
          </div>
          {error && <p className="text-red-600 text-sm w-full">{error}</p>}
          <button
            type="submit"
            disabled={generating}
            className="bg-blue-600 text-white px-4 py-2 rounded-lg text-sm hover:bg-blue-700 disabled:opacity-50 flex items-center gap-2"
          >
            {generating && (
              <span className="animate-spin w-4 h-4 border-2 border-white border-t-transparent rounded-full" />
            )}
            {generating ? "Sending to Grok…" : "Generate with Grok AI"}
          </button>
        </form>
      </div>

      {/* Reports table */}
      <div className="bg-white rounded-xl shadow overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-gray-50 border-b">
            <tr>
              {["Title", "Type", "Status", "Created", "Actions"].map((h) => (
                <th key={h} className="px-4 py-3 text-left font-medium text-gray-600">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y">
            {reports.length === 0 && (
              <tr><td colSpan={5} className="px-4 py-8 text-center text-gray-400">No reports yet.</td></tr>
            )}
            {reports.map((r) => (
              <tr key={r.id} className="hover:bg-gray-50">
                <td className="px-4 py-3 font-medium">{r.title}</td>
                <td className="px-4 py-3 text-gray-500 capitalize">{r.report_type}</td>
                <td className="px-4 py-3">{statusBadge(r)}</td>
                <td className="px-4 py-3 text-gray-500">{new Date(r.created_at).toLocaleDateString()}</td>
                <td className="px-4 py-3 space-x-2">
                  {r.is_generated && (
                    <>
                      <button onClick={() => setSelected(r)} className="text-blue-600 hover:underline text-xs">View</button>
                      <button onClick={() => downloadTxt(r)} className="text-gray-600 hover:underline text-xs">↓ TXT</button>
                      <button onClick={() => downloadMd(r)} className="text-gray-600 hover:underline text-xs">↓ MD</button>
                    </>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* View modal */}
      {selected && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-xl w-full max-w-2xl max-h-[85vh] flex flex-col">
            <div className="flex justify-between items-start p-6 border-b">
              <div>
                <h3 className="font-bold text-lg">{selected.title}</h3>
                <p className="text-xs text-gray-500 mt-0.5">
                  {selected.report_type} · Generated {new Date(selected.generated_at).toLocaleString()}
                </p>
              </div>
              <button onClick={() => setSelected(null)} className="text-gray-400 hover:text-gray-600 text-xl leading-none">×</button>
            </div>

            <div className="overflow-y-auto flex-1 p-6">
              <pre className="whitespace-pre-wrap text-sm text-gray-700 bg-gray-50 rounded-lg p-4 leading-relaxed">
                {selected.content}
              </pre>
            </div>

            <div className="p-4 border-t flex gap-2 justify-end">
              <button
                onClick={() => downloadTxt(selected)}
                className="px-4 py-2 border rounded-lg text-sm hover:bg-gray-50"
              >
                ↓ Download TXT
              </button>
              <button
                onClick={() => downloadMd(selected)}
                className="px-4 py-2 border rounded-lg text-sm hover:bg-gray-50"
              >
                ↓ Download Markdown
              </button>
              <button onClick={() => setSelected(null)} className="px-4 py-2 bg-gray-800 text-white rounded-lg text-sm">
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
