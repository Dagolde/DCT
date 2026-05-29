"use client";
import { useEffect, useState } from "react";
import api from "@/lib/api";

export default function SettingsPage() {
  const [profile, setProfile] = useState({ name: "", slug: "", email: "", phone: "" });
  const [retention, setRetention] = useState("");
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    api.get("/admin/profile/").then((r) => {
      setProfile({ name: r.data.name || "", slug: r.data.slug || "", email: r.data.email || "", phone: r.data.phone || "" });
      setRetention(r.data.data_retention_days || "");
    });
  }, []);

  const saveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.patch("/admin/profile/", profile);
    setSaved(true); setTimeout(() => setSaved(false), 2000);
  };

  const saveRetention = async () => {
    await api.patch("/admin/data-retention/", { data_retention_days: Number(retention) });
    setSaved(true); setTimeout(() => setSaved(false), 2000);
  };

  return (
    <div className="space-y-6 max-w-2xl">
      <h2 className="text-2xl font-bold">Organization Settings</h2>
      {saved && <div className="bg-green-50 text-green-700 px-4 py-2 rounded-lg text-sm">Settings saved.</div>}
      <div className="bg-white rounded-xl shadow p-6">
        <h3 className="font-semibold mb-4">Organization Profile</h3>
        <form onSubmit={saveProfile} className="space-y-3">
          <div>
            <label className="block text-sm font-medium mb-1">Organization Name</label>
            <input className="w-full border rounded-lg px-3 py-2" value={profile.name} onChange={(e) => setProfile({ ...profile, name: e.target.value })} />
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">Slug</label>
            <input className="w-full border rounded-lg px-3 py-2" value={profile.slug} onChange={(e) => setProfile({ ...profile, slug: e.target.value })} />
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">Contact Email</label>
            <input type="email" className="w-full border rounded-lg px-3 py-2" value={profile.email} onChange={(e) => setProfile({ ...profile, email: e.target.value })} />
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">Phone</label>
            <input className="w-full border rounded-lg px-3 py-2" value={profile.phone} onChange={(e) => setProfile({ ...profile, phone: e.target.value })} />
          </div>
          <button type="submit" className="bg-blue-600 text-white px-4 py-2 rounded-lg text-sm hover:bg-blue-700">Save Profile</button>
        </form>
      </div>
      <div className="bg-white rounded-xl shadow p-6">
        <h3 className="font-semibold mb-4">Data Retention Policy</h3>
        <div className="flex gap-3 items-end">
          <div className="flex-1">
            <label className="block text-sm font-medium mb-1">Retain submissions for (days)</label>
            <input type="number" min={1} max={3650} className="w-full border rounded-lg px-3 py-2" value={retention} onChange={(e) => setRetention(e.target.value)} placeholder="1–3650 days" />
          </div>
          <button onClick={saveRetention} className="bg-blue-600 text-white px-4 py-2 rounded-lg text-sm hover:bg-blue-700">Save</button>
        </div>
        <p className="text-xs text-gray-400 mt-2">Submissions older than this threshold will be archived and excluded from analytics.</p>
      </div>
    </div>
  );
}
