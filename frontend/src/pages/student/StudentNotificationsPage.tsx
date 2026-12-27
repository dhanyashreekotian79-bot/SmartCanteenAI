import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { NotificationPanel } from "@/components/shared/NotificationPanel";
import { ErrorState } from "@/components/shared/States";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { api } from "@/services/api";
import { formatRelativeTime } from "@/lib/utils";

export function StudentNotificationsPage() {
  const queryClient = useQueryClient();
  const [unreadOnly, setUnreadOnly] = useState(false);

  const query = useQuery({
    queryKey: ["notifications", unreadOnly],
    queryFn: () => api.notifications(unreadOnly),
  });

  const markRead = useMutation({
    mutationFn: (id: number) => api.markNotificationRead(id),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["notifications"] }),
  });

  const markAll = useMutation({
    mutationFn: api.markAllNotificationsRead,
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["notifications"] }),
  });

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="font-display text-3xl font-extrabold text-forest">Notifications</h1>
        <p className="text-sm text-charcoal-muted">
          Order acceptance, preparation progress, ready-for-pickup alerts, and canteen announcements.
        </p>
      </div>

      <Tabs value={unreadOnly ? "unread" : "all"} onValueChange={(v) => setUnreadOnly(v === "unread")}>
        <TabsList>
          <TabsTrigger value="all">All</TabsTrigger>
          <TabsTrigger value="unread">Unread</TabsTrigger>
        </TabsList>
      </Tabs>

      {query.isLoading ? (
        <Skeleton className="h-64 w-full rounded-2xl" />
      ) : query.isError ? (
        <ErrorState message="Could not load notifications." onRetry={() => void query.refetch()} />
      ) : (
        <NotificationPanel
          items={(query.data?.items ?? []).map((n) => ({
            id: n.id,
            title: n.title,
            message: n.message,
            severity: n.severity,
            timeLabel: formatRelativeTime(n.created_at),
            isRead: n.is_read,
          }))}
          onMarkAllRead={() => markAll.mutate()}
          onItemClick={(item) => {
            if (!item.isRead) markRead.mutate(Number(item.id));
          }}
        />
      )}
    </div>
  );
}
