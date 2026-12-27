import { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  AlertTriangle,
  CalendarClock,
  CheckCircle2,
  Play,
  RefreshCw,
  RotateCcw,
  Send,
  ShieldAlert,
  Sparkles,
  Wrench,
} from "lucide-react";
import { AgentHealthIndicator, ToolExecutionTimeline } from "@/components/ai/AgentControlComponents";
import { StatusBadge } from "@/components/shared/StatusBadges";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useToast } from "@/components/ui/toast";
import { getStoredToken } from "@/services/api";
import { formatRelativeTime } from "@/lib/utils";

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) || "/api/v1";

async function agentReq<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(init.headers ?? {});
  if (init.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const res = await fetch(`${API_BASE}${path}`, { ...init, headers });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body?.error?.message ?? `Request failed (${res.status})`);
  }
  return (await res.json()) as T;
}

interface AgentStatus {
  agent_name: string;
  execution_mode: string;
  registered_tools_count: number;
  total_runs: number;
  failed_tasks: number;
  current_task?: string | null;
  scheduled_tasks_count: number;
  pending_approvals: number;
  active_alerts: number;
  demand_prediction_status: string;
  inventory_monitoring_status: string;
  last_successful_execution_at?: string | null;
  last_run_at?: string | null;
  last_run_status: string;
  scheduler_running: boolean;
}

interface ActivityEvent {
  id: string;
  timestamp: string;
  category: string;
  status: string;
  message: string;
}

interface ToolCatalogItem {
  name: string;
  agent_name: string;
  description: string;
  safety_level: string;
  allowed_roles: string[];
}

interface AgentLogView {
  id: number;
  trigger_source: string;
  actor_role: string;
  execution_mode: string;
  intent: string;
  user_prompt?: string | null;
  final_summary?: string | null;
  status: string;
  duration_ms?: number | null;
  started_at: string;
  tool_calls: {
    id: number;
    tool_name: string;
    safety_level: string;
    execution_status: string;
    verification_status: string;
    duration_ms: number;
  }[];
}

interface SchedulerView {
  running: boolean;
  jobs: {
    job_name: string;
    task_type: string;
    cadence: string;
    description: string;
    last_status: string;
    last_summary?: string | null;
  }[];
}

const QUICK_COMMANDS = [
  "Analyse tomorrow's breakfast demand.",
  "Check low stock ingredients and suggest restocks",
  "Identify delayed orders and slot capacity",
  "Analyse food wastage over the past week",
  "Generate daily operational summary",
];

const TASK_BUTTONS = [
  { key: "DEMAND", label: "Demand Analysis" },
  { key: "INVENTORY", label: "Inventory Check" },
  { key: "PREPARATION", label: "Prep Plan" },
  { key: "ORDERS", label: "Order Monitoring" },
  { key: "WASTAGE", label: "Waste Analysis" },
  { key: "SUMMARY", label: "Daily Summary" },
  { key: "EVALUATE", label: "Eval Predictions" },
];

export function AIControlCenterPage() {
  const { toast } = useToast();
  const qc = useQueryClient();
  const [command, setCommand] = useState("");
  const [lastResult, setLastResult] = useState<{ summary: string; tools_invoked: string[]; task_type: string; run_id: number } | null>(null);

  const statusQuery = useQuery({
    queryKey: ["agent-status"],
    queryFn: () => agentReq<AgentStatus>("/admin/agent/status"),
    refetchInterval: 10_000,
  });

  const activityQuery = useQuery({
    queryKey: ["agent-activity"],
    queryFn: () => agentReq<ActivityEvent[]>("/admin/agent/activity?limit=40"),
    refetchInterval: 8_000,
  });

  const toolsQuery = useQuery({
    queryKey: ["agent-tools"],
    queryFn: () => agentReq<ToolCatalogItem[]>("/admin/agent/tools"),
  });

  const logsQuery = useQuery({
    queryKey: ["agent-logs"],
    queryFn: () => agentReq<AgentLogView[]>("/admin/agent/logs?limit=25"),
    refetchInterval: 15_000,
  });

  const schedQuery = useQuery({
    queryKey: ["agent-scheduler"],
    queryFn: () => agentReq<SchedulerView>("/admin/agent/scheduler"),
    refetchInterval: 15_000,
  });

  const invalidateAll = () => {
    void qc.invalidateQueries({ queryKey: ["agent-status"] });
    void qc.invalidateQueries({ queryKey: ["agent-activity"] });
    void qc.invalidateQueries({ queryKey: ["agent-logs"] });
    void qc.invalidateQueries({ queryKey: ["agent-approvals"] });
    void qc.invalidateQueries({ queryKey: ["agent-scheduler"] });
  };

  const runTaskMutation = useMutation({
    mutationFn: (task_type: string) =>
      agentReq<{ summary: string; tools_invoked: string[]; task_type: string; run_id: number }>("/admin/agent/run-task", {
        method: "POST",
        body: JSON.stringify({ task_type }),
      }),
    onSuccess: (res) => {
      setLastResult(res);
      toast({ title: `${res.task_type} completed`, description: res.summary, variant: "success" });
      invalidateAll();
    },
    onError: (err) => toast({ title: "Agent error", description: err.message, variant: "error" }),
  });

  const chatMutation = useMutation({
    mutationFn: (message: string) =>
      agentReq<{ summary: string; tools_invoked: string[]; task_type: string; run_id: number }>("/admin/agent/chat", {
        method: "POST",
        body: JSON.stringify({ message }),
      }),
    onSuccess: (res) => {
      setLastResult(res);
      setCommand("");
      toast({ title: `Executed ${res.task_type}`, description: `${res.tools_invoked.length} tool(s) executed.`, variant: "success" });
      invalidateAll();
    },
    onError: (err) => toast({ title: "Command failed", description: err.message, variant: "error" }),
  });

  const retryMutation = useMutation({
    mutationFn: (logId: number) =>
      agentReq<{ summary: string; task_type: string }>(`/admin/agent/logs/${logId}/retry`, { method: "POST" }),
    onSuccess: (res) => {
      toast({ title: `Retried ${res.task_type}`, description: res.summary, variant: "success" });
      invalidateAll();
    },
    onError: (err) => toast({ title: "Retry failed", description: err.message, variant: "error" }),
  });

  const triggerJobMutation = useMutation({
    mutationFn: (jobName: string) =>
      agentReq<{ status: string; summary: string }>(`/admin/agent/scheduler/${jobName}/trigger`, {
        method: "POST",
      }),
    onSuccess: (res) => {
      toast({ title: `Job: ${res.status}`, description: res.summary, variant: res.status === "SKIPPED" ? "info" : "success" });
      invalidateAll();
    },
    onError: (err) => toast({ title: "Trigger failed", description: err.message, variant: "error" }),
  });

  const st = statusQuery.data;
  const latestLog = logsQuery.data?.[0];

  return (
    <div className="space-y-6">
      {/* Command Center Hero */}
      <section className="ai-grid-bg overflow-hidden rounded-3xl p-6 text-cream-light shadow-card sm:p-8">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-2">
            <Badge variant="ai-live">
              <Sparkles className="h-3.5 w-3.5 text-amber-harvest" />
              AI Control Center · {st?.registered_tools_count ?? 0} Registered Tools
            </Badge>
            <h1 className="font-display text-2xl font-extrabold sm:text-3xl">
              SmartCanteen Intelligent Manager
            </h1>
            <p className="max-w-2xl text-sm text-cream-light/75">
              Integrated autonomous manager connected across Menu, Orders, Inventory, Recipes,
              Preparation, Wastage, Reports, and Notifications.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button asChild variant="accent" size="sm" className="rounded-full">
              <Link to="/admin/recommendations">
                <ShieldAlert className="h-4 w-4" />
                Approval Center ({st?.pending_approvals ?? 0})
              </Link>
            </Button>
            <Button variant="ai-outline" size="sm" className="rounded-full" onClick={invalidateAll}>
              <RefreshCw className="h-3.5 w-3.5" />
              Sync
            </Button>
          </div>
        </div>

        <div className="mt-5">
          <AgentHealthIndicator
            mode={st?.execution_mode ?? "DETERMINISTIC_FALLBACK"}
            status={st?.scheduler_running ? "ONLINE" : "IDLE"}
            lastRunLabel={st?.last_successful_execution_at ? formatRelativeTime(st.last_successful_execution_at) : "never"}
          />
        </div>

        {/* 10-Metric Live AI Overview Grid */}
        <div className="mt-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          {[
            { label: "Operational Status", value: st?.last_run_status ?? "IDLE" },
            { label: "Current Task", value: st?.current_task ?? "Idle" },
            { label: "Scheduled Tasks", value: st?.scheduled_tasks_count ?? 6 },
            { label: "Total Executed", value: st?.total_runs ?? 0 },
            { label: "Failed Tasks", value: st?.failed_tasks ?? 0 },
            { label: "Pending Approvals", value: st?.pending_approvals ?? 0 },
            { label: "Active Alerts", value: st?.active_alerts ?? 0 },
            { label: "Last Success", value: st?.last_successful_execution_at ? formatRelativeTime(st.last_successful_execution_at) : "—" },
            { label: "Demand Status", value: st?.demand_prediction_status ?? "Not run" },
            { label: "Inventory Monitor", value: st?.inventory_monitoring_status ?? "—" },
          ].map((m) => (
            <div key={m.label} className="rounded-xl border border-white/10 bg-white/[0.05] p-3">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-sage-light">{m.label}</p>
              <p className="mt-1 truncate font-display text-sm font-bold text-white tabular-nums">{String(m.value)}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Main Tabbed Workspace */}
      <Tabs defaultValue="chat">
        <TabsList className="flex-wrap">
          <TabsTrigger value="chat">Agent Chat &amp; Trace</TabsTrigger>
          <TabsTrigger value="activity">Live Activity ({activityQuery.data?.length ?? 0})</TabsTrigger>
          <TabsTrigger value="scheduler">Scheduler Jobs</TabsTrigger>
          <TabsTrigger value="audit">Audit &amp; Retry</TabsTrigger>
          <TabsTrigger value="tools">Tool Registry ({toolsQuery.data?.length ?? 0})</TabsTrigger>
        </TabsList>

        {/* Agent Chat */}
        <TabsContent value="chat" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Operational Agent Chat</CardTitle>
              <CardDescription>
                Try multi-step requests like &ldquo;Analyse tomorrow&apos;s breakfast demand.&rdquo; — executes real tools and stages approval requests.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex flex-wrap gap-2">
                {QUICK_COMMANDS.map((q) => (
                  <button
                    key={q}
                    type="button"
                    onClick={() => chatMutation.mutate(q)}
                    className="rounded-full border border-cream-border bg-cream-light px-3 py-1.5 text-xs font-medium text-forest hover:border-forest"
                  >
                    {q}
                  </button>
                ))}
              </div>

              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (command.trim()) chatMutation.mutate(command.trim());
                }}
                className="flex flex-col gap-2 sm:flex-row"
              >
                <Input
                  placeholder="Ask SmartCanteen Intelligent Manager to run an analysis…"
                  className="h-11 rounded-full"
                  value={command}
                  onChange={(e) => setCommand(e.target.value)}
                />
                <Button type="submit" className="h-11 rounded-full px-6" disabled={chatMutation.isPending}>
                  <Send className="h-4 w-4" />
                  {chatMutation.isPending ? "Executing…" : "Run Agent"}
                </Button>
              </form>

              <div className="flex flex-wrap gap-1.5 border-t border-cream-border/70 pt-3">
                {TASK_BUTTONS.map((t) => (
                  <Button
                    key={t.key}
                    variant="outline"
                    size="sm"
                    disabled={runTaskMutation.isPending}
                    onClick={() => runTaskMutation.mutate(t.key)}
                  >
                    {t.label}
                  </Button>
                ))}
              </div>

              {lastResult && (
                <div className="rounded-2xl border border-sage/40 bg-sage-tint/50 p-4 text-sm">
                  <div className="flex items-center justify-between gap-2">
                    <span className="inline-flex items-center gap-1.5 font-display font-bold text-forest">
                      <CheckCircle2 className="h-4 w-4 text-sage-dark" />
                      Run #{lastResult.run_id} · {lastResult.task_type}
                    </span>
                    <Badge variant="sage">{lastResult.tools_invoked.length} tools executed</Badge>
                  </div>
                  <p className="mt-1.5 text-charcoal">{lastResult.summary}</p>
                  <p className="mt-2 text-xs text-charcoal-muted">
                    Execution chain: <code>{lastResult.tools_invoked.join(" → ")}</code>
                  </p>
                </div>
              )}

              {latestLog && latestLog.tool_calls.length > 0 && (
                <div className="ai-grid-bg rounded-2xl p-5">
                  <p className="mb-3 text-xs font-bold uppercase tracking-[0.14em] text-sage-light">
                    Verified Tool Trace (Run #{latestLog.id})
                  </p>
                  <ToolExecutionTimeline
                    items={latestLog.tool_calls.map((tc) => ({
                      id: String(tc.id),
                      toolName: tc.tool_name,
                      safetyLevel: tc.safety_level as "READ_ONLY" | "ADVISORY_WRITE" | "APPROVAL_REQUIRED",
                      status: tc.execution_status === "SUCCESS" ? "SUCCESS" : tc.execution_status === "STAGED" ? "STAGED" : "FAILED",
                      durationMs: tc.duration_ms,
                      summary: `${tc.execution_status} · ${tc.verification_status}`,
                    }))}
                  />
                </div>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        {/* Chronological Live Activity Stream */}
        <TabsContent value="activity">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Activity className="h-5 w-5 text-forest" />
                Live Chronological Activity Stream
              </CardTitle>
              <CardDescription>Real backend database events auto-polled every 8 seconds.</CardDescription>
            </CardHeader>
            <CardContent className="max-h-[480px] divide-y divide-surface-border/70 overflow-y-auto text-xs">
              {(activityQuery.data ?? []).length === 0 ? (
                <p className="py-8 text-center text-charcoal-muted">No agent events yet. Run an analysis task to generate live activity.</p>
              ) : (
                activityQuery.data?.map((ev) => (
                  <div key={ev.id} className="flex flex-wrap items-center justify-between gap-2 py-3">
                    <div className="flex items-center gap-2.5 min-w-0">
                      <span className="shrink-0 font-mono text-[11px] font-semibold text-charcoal-subtle tabular-nums">
                        {new Date(ev.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                      </span>
                      <Badge variant="outline" className="text-[10px]">{ev.category}</Badge>
                      <span className="truncate font-medium text-charcoal">{ev.message}</span>
                    </div>
                    <StatusBadge status={ev.status} />
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </TabsContent>

        {/* Scheduler */}
        <TabsContent value="scheduler">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <CalendarClock className="h-5 w-5 text-forest" />
                  Background Scheduler Jobs
                </CardTitle>
                <CardDescription>Singleton APScheduler guarded against duplicate execution.</CardDescription>
              </div>
              <Badge variant={schedQuery.data?.running ? "success" : "amber"}>
                {schedQuery.data?.running ? "RUNNING" : "STANDBY"}
              </Badge>
            </CardHeader>
            <CardContent className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
              {(schedQuery.data?.jobs ?? []).map((job) => (
                <div key={job.job_name} className="flex flex-col justify-between rounded-xl border border-surface-border bg-surface-muted/50 p-4">
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-display text-xs font-bold text-forest">{job.job_name.replace(/_/g, " ")}</span>
                      <StatusBadge status={job.last_status} />
                    </div>
                    <p className="mt-1 text-[11px] font-semibold text-sage-dark">{job.cadence}</p>
                    <p className="mt-1 text-xs text-charcoal-muted">{job.description}</p>
                  </div>
                  <Button
                    size="sm"
                    variant="outline"
                    className="mt-3 w-full bg-white"
                    disabled={triggerJobMutation.isPending}
                    onClick={() => triggerJobMutation.mutate(job.job_name)}
                  >
                    <Play className="h-3 w-3" />
                    Trigger Safely
                  </Button>
                </div>
              ))}
            </CardContent>
          </Card>
        </TabsContent>

        {/* Audit & Authorized Retry */}
        <TabsContent value="audit">
          <Card>
            <CardHeader>
              <CardTitle>AI Audit Logs &amp; Failure Retry</CardTitle>
              <CardDescription>Every execution record is preserved; failed runs can be safely retried.</CardDescription>
            </CardHeader>
            <CardContent className="max-h-[480px] divide-y divide-surface-border/70 overflow-y-auto text-xs">
              {(logsQuery.data ?? []).map((log) => (
                <div key={log.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex items-center gap-2">
                      <span className="font-bold text-forest">#{log.id} · {log.intent}</span>
                      <Badge variant="cream">{log.trigger_source}</Badge>
                      <StatusBadge status={log.status} />
                    </div>
                    <p className="text-charcoal-muted">{log.final_summary}</p>
                    <p className="text-[10px] text-charcoal-subtle">
                      {log.tool_calls.length} tool(s) · {log.duration_ms ?? 0}ms · {formatRelativeTime(log.started_at)}
                    </p>
                  </div>
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={retryMutation.isPending}
                    onClick={() => retryMutation.mutate(log.id)}
                  >
                    <RotateCcw className="h-3.5 w-3.5" />
                    Retry
                  </Button>
                </div>
              ))}
            </CardContent>
          </Card>
        </TabsContent>

        {/* Tool Registry */}
        <TabsContent value="tools">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2"><Wrench className="h-4 w-4 text-forest" /> Registered Python Tool Catalog</CardTitle>
            </CardHeader>
            <CardContent className="grid gap-3 md:grid-cols-2">
              {(toolsQuery.data ?? []).map((t) => (
                <div key={t.name} className="rounded-xl border border-surface-border p-3.5 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <code className="font-bold text-forest">{t.name}</code>
                    <Badge variant={t.safety_level === "APPROVAL_REQUIRED" ? "amber" : "sage"}>
                      {t.safety_level}
                    </Badge>
                  </div>
                  <p className="mt-1 font-semibold text-sage-dark">{t.agent_name}</p>
                  <p className="mt-0.5 text-charcoal-muted">{t.description}</p>
                </div>
              ))}
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>

      {(st?.failed_tasks ?? 0) > 0 && (
        <div className="flex items-center gap-3 rounded-2xl border border-danger/30 bg-danger-tint p-4 text-xs font-medium text-danger">
          <AlertTriangle className="h-5 w-5 shrink-0" />
          <span>{st?.failed_tasks} failed agent task(s) recorded. Normal canteen operations continue uninterrupted; inspect Audit &amp; Retry tab.</span>
        </div>
      )}
    </div>
  );
}
