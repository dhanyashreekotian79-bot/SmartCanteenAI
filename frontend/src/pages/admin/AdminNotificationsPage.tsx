import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BellRing, Megaphone, RefreshCw } from "lucide-react";
import { NotificationPanel } from "@/components/shared/NotificationPanel";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input, Textarea } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useToast } from "@/components/ui/toast";
import { api, getStoredToken } from "@/services/api";
import { formatRelativeTime } from "@/lib/utils";

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) || "/api/v1";

async function postAdmin<T>(path: string, body?: Record<string, unknown>): Promise<T> {
  const token = getStoredToken();
  const res = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err?.error?.message ?? `Request failed (${res.status})`);
  }
  return (await res.json()) as T;
}

export function AdminNotificationsPage() {
  const { toast } = useToast();
  const qc = useQueryClient();
  const [filter, setFilter] = useState("ALL");
  const [announceOpen, setAnnounceOpen] = useState(false);
  const [title, setTitle] = useState("");
  const [message, setMessage] = useState("");
  const [severity, setSeverity] = useState("INFO");

  const query = useQuery({
    queryKey: ["admin-notifications"],
    queryFn: () => api.notifications(false),
    refetchInterval: 20_000,
  });

  const markRead = useMutation({
    mutationFn: (id: number) => api.markNotificationRead(id),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["admin-notifications"] }),
  });

  const markAll = useMutation({
    mutationFn: api.markAllNotificationsRead,
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["admin-notifications"] }),
  });

  const syncMutation = useMutation({
    mutationFn: () => postAdmin<{ created_alerts: number }>("/admin/notifications/sync-alerts"),
    onSuccess: (res) => {
      toast({
        title: "Operational alert scan complete",
        description: `${res.created_alerts} new alert(s) generated.`,
        variant: "success",
      });
      void qc.invalidateQueries({ queryKey: ["admin-notifications"] });
    },
    onError: (err) => toast({ title: "Scan failed", description: err.message, variant: "error" }),
  });

  const announceMutation = useMutation({
    mutationFn: () => postAdmin<{ recipients: number }>("/admin/notifications/announce", { title, message, severity }),
    onSuccess: (res) => {
      toast({ title: "Announcement broadcasted", description: `Delivered to ${res.recipients} student(s).`, variant: "success" });
      setAnnounceOpen(false);
      setTitle("");
      setMessage("");
    },
    onError: (err) => toast({ title: "Broadcast failed", description: err.message, variant: "error" }),
  });

  const rawItems = query.data?.items ?? [];
  const filtered = rawItems.filter((n) => {
    if (filter === "ALL") return true;
    if (filter === "UNREAD") return !n.is_read;
    if (filter === "INVENTORY") return ["LOW_STOCK", "EXPIRY_ALERT", "PREP_SHORTAGE"].includes(n.notification_type);
    if (filter === "ORDERS") return ["ORDER_UPDATE", "ORDER_DELAY"].includes(n.notification_type);
    if (filter === "WASTAGE") return n.notification_type === "WASTAGE_ALERT";
    if (filter === "AI") return ["AI_APPROVAL", "AI_PREDICTION", "AGENT_FAILURE"].includes(n.notification_type);
    return true;
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-extrabold text-forest sm:text-3xl">Notifications Center</h1>
          <p className="text-sm text-charcoal-muted">
            Monitor low stock, expiry, delays, wastage, AI approvals, agent failures, and broadcast student announcements.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" size="sm" className="bg-white" disabled={syncMutation.isPending} onClick={() => syncMutation.mutate()}>
            <RefreshCw className="h-3.5 w-3.5" />
            Run Alert Scan
          </Button>
          <Button size="sm" className="rounded-full" onClick={() => setAnnounceOpen(true)}>
            <Megaphone className="h-3.5 w-3.5" />
            Announce to Students
          </Button>
        </div>
      </div>

      <Tabs value={filter} onValueChange={setFilter}>
        <TabsList className="flex-wrap">
          <TabsTrigger value="ALL">All</TabsTrigger>
          <TabsTrigger value="UNREAD">Unread ({query.data?.unread_count ?? 0})</TabsTrigger>
          <TabsTrigger value="INVENTORY">Inventory &amp; Prep</TabsTrigger>
          <TabsTrigger value="ORDERS">Orders &amp; Delays</TabsTrigger>
          <TabsTrigger value="WASTAGE">Wastage</TabsTrigger>
          <TabsTrigger value="AI">AI &amp; Agent</TabsTrigger>
        </TabsList>
      </Tabs>

      <NotificationPanel
        items={filtered.map((n) => ({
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

      <Dialog open={announceOpen} onOpenChange={setAnnounceOpen}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <BellRing className="h-4 w-4 text-forest" />
              Broadcast Canteen Announcement
            </DialogTitle>
            <DialogDescription>Delivers directly to every active student notification inbox.</DialogDescription>
          </DialogHeader>
          <div className="space-y-3">
            <div className="space-y-1">
              <Label>Title</Label>
              <Input placeholder="e.g., Special Menu Tomorrow" value={title} onChange={(e) => setTitle(e.target.value)} />
            </div>
            <div className="space-y-1">
              <Label>Message</Label>
              <Textarea placeholder="Announcement details…" value={message} onChange={(e) => setMessage(e.target.value)} />
            </div>
            <div className="space-y-1">
              <Label>Priority</Label>
              <Select value={severity} onValueChange={setSeverity}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="INFO">Info</SelectItem>
                  <SelectItem value="SUCCESS">Good News / Special</SelectItem>
                  <SelectItem value="WARNING">Schedule Notice</SelectItem>
                  <SelectItem value="CRITICAL">Urgent</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setAnnounceOpen(false)}>Cancel</Button>
            <Button disabled={title.length < 3 || message.length < 5 || announceMutation.isPending} onClick={() => announceMutation.mutate()}>
              Send Broadcast
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
