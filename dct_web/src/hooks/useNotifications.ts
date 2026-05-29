"use client";
import { useState, useCallback } from "react";
import { useWebSocket } from "./useWebSocket";

export interface AppNotification {
  id: string;
  type: string;
  title: string;
  message: string;
  is_read: boolean;
  created_at: string;
}

export function useNotifications(userId: string | null) {
  const [unreadCount, setUnreadCount] = useState(0);
  const [notifications, setNotifications] = useState<AppNotification[]>([]);

  const wsUrl = userId
    ? `${process.env.NEXT_PUBLIC_WS_URL}/ws/notifications/${userId}/`
    : "";

  const handleMessage = useCallback((data: unknown) => {
    const msg = data as { type: string; data: AppNotification };
    if (msg?.type === "notification") {
      setNotifications((prev) => [msg.data, ...prev]);
      setUnreadCount((c) => c + 1);
    }
  }, []);

  useWebSocket(wsUrl, handleMessage);

  const markRead = useCallback((id: string) => {
    setNotifications((prev) =>
      prev.map((n) => (n.id === id ? { ...n, is_read: true } : n))
    );
    setUnreadCount((c) => Math.max(0, c - 1));
  }, []);

  const markAllRead = useCallback(() => {
    setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
    setUnreadCount(0);
  }, []);

  return { notifications, unreadCount, markRead, markAllRead };
}
