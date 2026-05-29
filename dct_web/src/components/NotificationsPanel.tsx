"use client";
import { useState } from "react";
import { useNotifications } from "@/hooks/useNotifications";
import api from "@/lib/api";

interface Props { userId: string | null; }

export default function NotificationsPanel({ userId }: Props) {
  const { notifications, unreadCount, markRead, markAllRead } = useNotifications(userId);
  const [open, setOpen] = useState(false);

  const handleMarkRead = async (id: string) => {
    await api.post(`/notifications/${id}/read/`);
    markRead(id);
  };

  const handleMarkAllRead = async () => {
    await api.post("/notifications/read-all/");
    markAllRead();
  };

  return (
    <div className="relative">
      <button onClick={() => setOpen(!open)} className="relative p-2 rounded-lg hover:bg-gray-100">
        <span className="text-xl">🔔</span>
        {unreadCount > 0 && (
          <span className="absolute -top-1 -right-1 bg-red-500 text-white text-xs rounded-full w-5 h-5 flex items-center justify-center">
            {unreadCount > 9 ? "9+" : unreadCount}
          </span>
        )}
      </button>

      {open && (
        <div className="absolute right-0 top-10 w-80 bg-white rounded-xl shadow-lg border z-50">
          <div className="flex justify-between items-center px-4 py-3 border-b">
            <h3 className="font-semibold text-sm">Notifications</h3>
            {unreadCount > 0 && (
              <button onClick={handleMarkAllRead} className="text-xs text-blue-600 hover:underline">Mark all read</button>
            )}
          </div>
          <div className="max-h-80 overflow-y-auto divide-y">
            {notifications.length === 0 && (
              <p className="text-sm text-gray-400 text-center py-6">No notifications</p>
            )}
            {notifications.map((n) => (
              <div key={n.id} className={`px-4 py-3 cursor-pointer hover:bg-gray-50 ${!n.is_read ? "bg-blue-50" : ""}`}
                onClick={() => !n.is_read && handleMarkRead(n.id)}>
                <p className="text-sm font-medium">{n.title}</p>
                <p className="text-xs text-gray-500 mt-0.5">{n.message}</p>
                <p className="text-xs text-gray-400 mt-1">{new Date(n.created_at).toLocaleString()}</p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
