import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, ShieldCheck, Sliders, XCircle } from "lucide-react";
import { EmptyState } from "@/components/shared/States";
import { StatusBadge } from "@/components/shared/StatusBadges";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input, Textarea } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useToast } from "@/components/ui/toast";
import { getStoredToken } from "@/services/api";
import { formatRelativeTime } from "@/lib/utils";

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) || "/api/v1";

interface ApprovalRow {
  id: number;
  recommendation_type: string;
  title: string;
  rationale: string;
  action_tool_name?: string | null;
  action_payload_json?: string | null;
  evidence_json?: string | null;
  priority: string;
  status: string;
  decision_note?: string | null;
  execution_result_json?: string | null;
  created_at: string;
}

async function req<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body?.error?.message ?? `Request failed (${res.status})`);
  }
  return (await res.json()) as T;
}

function parseJson(raw?: string | null): Record<string, unknown> {
  if (!raw) return {};
  try {
    return JSON.parse(raw) as Record<string, unknown>;
  } catch {
    return {};
  }
}

export function AdminApprovalsPage() {
  const { toast } = useToast();
  const qc = useQueryClient();
  const [filter, setFilter] = useState("PENDING_APPROVAL");
  const [reviewing, setReviewing] = useState<ApprovalRow | null>(null);
  const [modQty, setModQty] = useState("");
  const [comment, setComment] = useState("");

  const query = useQuery({
    queryKey: ["agent-approvals", filter],
    queryFn: () =>
      req<ApprovalRow[]>(
        filter === "ALL" ? "/admin/agent/approvals" : `/admin/agent/approvals?status=${filter}`
      ),
  });

  const decide = useMutation({
    mutationFn: ({ id, action, note, qty }: { id: number; action: "approve" | "reject"; note: string; qty?: number }) =>
      req<ApprovalRow>(`/admin/agent/approvals/${id}/${action}`, {
        method: "POST",
        body: JSON.stringify({
          decision_note: note || undefined,
          ...(action === "approve" && qty ? { modified_quantity: qty } : {}),
        }),
      }),
    onSuccess: (res) => {
      toast({
        title: res.status === "EXECUTED" ? "Approved & Applied" : `Proposal ${res.status.toLowerCase()}`,
        description: res.status === "EXECUTED" ? "Changes have been saved." : "No changes were made.",
        variant: res.status === "EXECUTED" ? "success" : "warning",
      });
      setReviewing(null);
      setComment("");
      setModQty("");
      void qc.invalidateQueries({ queryKey: ["agent-approvals"] });
      void qc.invalidateQueries({ queryKey: ["agent-status"] });
      void qc.invalidateQueries({ queryKey: ["agent-activity"] });
      void qc.invalidateQueries({ queryKey: ["admin-dashboard"] });
      void qc.invalidateQueries({ queryKey: ["admin-ingredients"] });
      void qc.invalidateQueries({ queryKey: ["admin-preparations"] });
    },
    onError: (err) => toast({ title: "Decision failed", description: err.message, variant: "error" }),
  });

  const openReview = (row: ApprovalRow) => {
    const payload = parseJson(row.action_payload_json);
    const defaultQty = payload.quantity ?? payload.planned_quantity;
    setModQty(defaultQty !== undefined ? String(defaultQty) : "");
    setComment("");
    setReviewing(row);
  };

  const rows = query.data ?? [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-extrabold text-forest sm:text-3xl">
          AI Approvals
        </h1>
        <p className="text-sm text-charcoal-muted">
          Review suggested restocks and cooking plans, adjust quantities, and approve or reject.
        </p>
      </div>

      <Tabs value={filter} onValueChange={setFilter}>
        <TabsList className="flex-wrap">
          <TabsTrigger value="PENDING_APPROVAL">Pending Approval</TabsTrigger>
          <TabsTrigger value="EXECUTED">Executed</TabsTrigger>
          <TabsTrigger value="REJECTED">Rejected</TabsTrigger>
          <TabsTrigger value="FAILED">Failed</TabsTrigger>
          <TabsTrigger value="ALL">All</TabsTrigger>
        </TabsList>
      </Tabs>

      {rows.length === 0 ? (
        <EmptyState
          icon={ShieldCheck}
          title="No items in this list"
          description="Run Demand Analysis or Inventory Check in AI Assistant to generate new suggestions."
        />
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          {rows.map((rec) => {
            const evidence = parseJson(rec.evidence_json);
            const execRes = parseJson(rec.execution_result_json);
            const agentLabel =
              rec.recommendation_type === "RESTOCK" ? "Inventory Intelligence" : "Food Preparation Intelligence";
            return (
              <div key={rec.id} className="space-y-3 rounded-2xl border border-cream-border bg-white p-5 shadow-panel">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="amber">{rec.recommendation_type}</Badge>
                    <StatusBadge status={rec.priority} />
                  </div>
                  <StatusBadge status={rec.status} />
                </div>

                <div>
                  <h3 className="font-display text-base font-bold text-forest">{rec.title}</h3>
                  <p className="mt-0.5 text-[11px] font-semibold text-sage-dark">Agent: {agentLabel} · Requires Admin Approval</p>
                  <p className="mt-1.5 text-sm text-charcoal-muted">{rec.rationale}</p>
                </div>

                {Object.keys(evidence).length > 0 && (
                  <div className="grid grid-cols-2 gap-1.5 rounded-xl bg-cream-light/80 p-3 text-[11px]">
                    {Object.entries(evidence).slice(0, 4).map(([k, v]) => (
                      <div key={k} className="truncate">
                        <span className="text-charcoal-subtle">{k.replace(/_/g, " ")}: </span>
                        <span className="font-semibold text-forest tabular-nums">{String(v)}</span>
                      </div>
                    ))}
                  </div>
                )}

                {Object.keys(execRes).length > 0 && (
                  <div className="rounded-xl bg-sage-tint/60 p-2.5 text-[11px] text-forest">
                    <span className="font-bold">Applied</span>
                    {execRes.executed_quantity !== undefined && (
                      <span> · Quantity: {String(execRes.executed_quantity)}</span>
                    )}
                    {execRes.stock_after !== undefined && (
                      <span> · New stock: {String(execRes.stock_after)}</span>
                    )}
                    {execRes.preparation_batch_id !== undefined && (
                      <span> · Batch #{String(execRes.preparation_batch_id)} scheduled</span>
                    )}
                  </div>
                )}

                <div className="flex items-center justify-between border-t border-cream-border/70 pt-3">
                  <span className="text-[11px] text-charcoal-subtle">
                    {formatRelativeTime(rec.created_at)}
                  </span>
                  {rec.status === "PENDING_APPROVAL" && (
                    <Button size="sm" onClick={() => openReview(rec)}>
                      <Sliders className="h-3.5 w-3.5" />
                      Review &amp; Decide
                    </Button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      <Dialog open={reviewing !== null} onOpenChange={(o) => !o && setReviewing(null)}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>{reviewing?.title}</DialogTitle>
            <DialogDescription>{reviewing?.rationale}</DialogDescription>
          </DialogHeader>
          <div className="space-y-3 py-1">
            {modQty !== "" && (
              <div className="space-y-1">
                <Label>Modify Quantity before executing</Label>
                <Input
                  type="number"
                  step="0.01"
                  min="0.01"
                  value={modQty}
                  onChange={(e) => setModQty(e.target.value)}
                />
              </div>
            )}
            <div className="space-y-1">
              <Label>Administrator Comment</Label>
              <Textarea
                placeholder="Reason for approving, adjusting, or rejecting…"
                value={comment}
                onChange={(e) => setComment(e.target.value)}
              />
            </div>
          </div>
          <DialogFooter>
            <Button
              variant="outline"
              disabled={decide.isPending}
              onClick={() => reviewing && decide.mutate({ id: reviewing.id, action: "reject", note: comment })}
            >
              <XCircle className="h-3.5 w-3.5" />
              Reject
            </Button>
            <Button
              disabled={decide.isPending}
              onClick={() =>
                reviewing &&
                decide.mutate({
                  id: reviewing.id,
                  action: "approve",
                  note: comment,
                  qty: modQty ? Number(modQty) : undefined,
                })
              }
            >
              <CheckCircle2 className="h-3.5 w-3.5" />
              Approve &amp; Execute
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
