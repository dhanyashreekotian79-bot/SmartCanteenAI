import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Save, Shield } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useToast } from "@/components/ui/toast";
import { adminApi } from "@/services/adminApi";
import { formatRelativeTime } from "@/lib/utils";

export function AdminSettingsPage() {
  const { toast } = useToast();
  const qc = useQueryClient();
  const [draft, setDraft] = useState<Record<string, string>>({});

  const settingsQuery = useQuery({ queryKey: ["admin-settings"], queryFn: adminApi.settings });
  const logsQuery = useQuery({ queryKey: ["admin-audit-logs"], queryFn: adminApi.auditLogs });

  useEffect(() => {
    if (settingsQuery.data) {
      const next: Record<string, string> = {};
      for (const s of settingsQuery.data) next[s.key] = s.value;
      setDraft(next);
    }
  }, [settingsQuery.data]);

  const saveMutation = useMutation({
    mutationFn: () => adminApi.updateSettings(draft),
    onSuccess: () => {
      toast({ title: "System settings saved", variant: "success" });
      void qc.invalidateQueries({ queryKey: ["admin-settings"] });
      void qc.invalidateQueries({ queryKey: ["admin-audit-logs"] });
    },
    onError: (err) => toast({ title: "Save failed", description: err.message, variant: "error" }),
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-extrabold text-forest sm:text-3xl">System Settings</h1>
          <p className="text-sm text-charcoal-muted">Configure canteen hours, buffers, cancellation rules, notifications, and AI toggles.</p>
        </div>
        <Button onClick={() => saveMutation.mutate()} disabled={saveMutation.isPending} className="rounded-full">
          <Save className="h-4 w-4" />
          {saveMutation.isPending ? "Saving…" : "Save Changes"}
        </Button>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Operational Configuration</CardTitle>
          <CardDescription>All changes are audited and applied live across portals.</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2">
          {(settingsQuery.data ?? []).map((s) => (
            <div key={s.key} className="space-y-1">
              <Label htmlFor={`set-${s.key}`} className="text-xs font-semibold text-forest">
                {s.key.replace(/_/g, " ").toUpperCase()}
              </Label>
              <Input
                id={`set-${s.key}`}
                value={draft[s.key] ?? s.value}
                onChange={(e) => setDraft({ ...draft, [s.key]: e.target.value })}
              />
              <p className="text-[11px] text-charcoal-subtle">{s.description}</p>
            </div>
          ))}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Shield className="h-4 w-4 text-forest" />
            Security &amp; Action Audit Log
          </CardTitle>
        </CardHeader>
        <CardContent className="max-h-72 divide-y divide-surface-border/70 overflow-y-auto text-xs">
          {(logsQuery.data ?? []).map((log) => (
            <div key={log.id} className="flex items-center justify-between gap-2 py-2.5">
              <div>
                <p className="font-semibold text-forest">{log.action}</p>
                <p className="text-[11px] text-charcoal-subtle">{log.entity_type} #{log.entity_id ?? "—"} · {log.actor_role}</p>
              </div>
              <span className="text-[10px] text-charcoal-subtle">{formatRelativeTime(log.created_at)}</span>
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}
