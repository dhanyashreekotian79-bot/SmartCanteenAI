import { Bell, CheckCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export interface NotificationItemView {
  id: string | number;
  title: string;
  message: string;
  severity: "INFO" | "WARNING" | "CRITICAL" | "SUCCESS";
  timeLabel: string;
  isRead: boolean;
}

export function NotificationPanel({
  items,
  onMarkAllRead,
  onItemClick,
  className,
}: {
  items: NotificationItemView[];
  onMarkAllRead?: () => void;
  onItemClick?: (item: NotificationItemView) => void;
  className?: string;
}) {
  const unreadCount = items.filter((i) => !i.isRead).length;
  const dotColor: Record<NotificationItemView["severity"], string> = {
    INFO: "bg-forest",
    SUCCESS: "bg-sage",
    WARNING: "bg-amber-harvest",
    CRITICAL: "bg-danger",
  };

  return (
    <div className={cn("overflow-hidden rounded-2xl border border-cream-border bg-white shadow-card", className)}>
      <div className="flex items-center justify-between border-b border-cream-border px-4 py-3">
        <div className="flex items-center gap-2">
          <Bell className="h-4 w-4 text-forest" />
          <h4 className="font-display text-sm font-bold text-forest">Notifications</h4>
          {unreadCount > 0 && (
            <span className="rounded-full bg-amber-harvest px-2 py-0.5 text-[11px] font-bold text-forest-deep tabular-nums">
              {unreadCount}
            </span>
          )}
        </div>
        {onMarkAllRead && unreadCount > 0 && (
          <Button variant="ghost" size="sm" onClick={onMarkAllRead} className="h-7 px-2 text-xs text-forest">
            <CheckCheck className="h-3.5 w-3.5" />
            Mark all
          </Button>
        )}
      </div>

      {items.length === 0 ? (
        <div className="px-4 py-8 text-center text-sm text-charcoal-muted">You are all caught up.</div>
      ) : (
        <div className="divide-y divide-cream-border/70">
          {items.map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => onItemClick?.(item)}
              className={cn(
                "flex w-full items-start gap-3 px-4 py-3.5 text-left transition-colors hover:bg-cream-light",
                !item.isRead && "bg-sage-tint/40"
              )}
            >
              <span className={cn("mt-1.5 h-2 w-2 shrink-0 rounded-full", dotColor[item.severity])} />
              <div className="min-w-0 flex-1">
                <div className="flex items-center justify-between gap-2">
                  <p className="truncate text-sm font-semibold text-forest">{item.title}</p>
                  <span className="shrink-0 text-[11px] text-charcoal-subtle">{item.timeLabel}</span>
                </div>
                <p className="mt-0.5 text-xs leading-relaxed text-charcoal-muted">{item.message}</p>
              </div>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
