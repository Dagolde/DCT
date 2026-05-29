"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import api from "@/lib/api";

interface Form { id: string; title: string; status: string; submission_count: number; created_at: string; }

export default function FormsPage() {
  const [forms, setForms] = useState<Form[]>([]);
  const load = () => api.get("/admin/forms/").then((r) => setForms(r.data.results || r.data));
  useEffect(() => { load(); }, []);

  const publish = async (id: string) => { await api.post(`/admin/forms/${id}/publish/`); load(); };
  const unpublish = async (id: string) => { await api.post(`/admin/forms/${id}/unpublish/`); load(); };
  const duplicate = async (id: string) => { await api.post(`/admin/forms/${id}/duplicate/`); load(); };
  const del = async (id: string) => { if (confirm("Delete this form?")) { await api.delete(`/admin/forms/${id}/`); load(); } };

  const statusBadge = (s: string) => {
    const c: Record<string, string> = { draft: "bg-gray-100 text-gray-700", published: "bg-green-100 text-green-700", archived: "bg-yellow-100 text-yellow-700" };
    return <span className={`px-2 py-1 rounded-full text-xs font-medium ${c[s] || ""}`}>{s}</span>;
  };

  return (
    <div>
      <div className="flex justify-between items-center mb-6">
        <h2 className="text-2xl font-bold">Forms</h2>
        <Link href="/admin/forms/new" className="bg-blue-600 text-white px-4 py-2 rounded-lg text-sm hover:bg-blue-700">
          + New Form
        </Link>
      </div>
      <div className="bg-white rounded-xl shadow overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-gray-50 border-b">
            <tr>
              {["Title", "Status", "Submissions", "Created", "Actions"].map((h) => (
                <th key={h} className="px-4 py-3 text-left font-medium text-gray-600">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y">
            {forms.map((f) => (
              <tr key={f.id} className="hover:bg-gray-50">
                <td className="px-4 py-3 font-medium">{f.title}</td>
                <td className="px-4 py-3">{statusBadge(f.status)}</td>
                <td className="px-4 py-3">{f.submission_count}</td>
                <td className="px-4 py-3 text-gray-500">{new Date(f.created_at).toLocaleDateString()}</td>
                <td className="px-4 py-3 space-x-2">
                  <Link href={`/admin/forms/${f.id}/edit`} className="text-blue-600 hover:underline text-xs">Edit</Link>
                  {f.status === "draft" && <button onClick={() => publish(f.id)} className="text-green-600 hover:underline text-xs">Publish</button>}
                  {f.status === "published" && <button onClick={() => unpublish(f.id)} className="text-yellow-600 hover:underline text-xs">Unpublish</button>}
                  <button onClick={() => duplicate(f.id)} className="text-purple-600 hover:underline text-xs">Duplicate</button>
                  <button onClick={() => del(f.id)} className="text-red-600 hover:underline text-xs">Delete</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
