import { useState } from "react";
import { ShieldAlert, Sparkles } from "lucide-react";
import {
  AgentHealthIndicator,
  RecommendationApprovalCard,
  ToolExecutionTimeline,
  type RecommendationCardModel,
  type ToolTraceItem,
} from "@/components/ai/AgentControlComponents";
import { Badge } from "@/components/ui/badge";
import { useToast } from "@/components/ui/toast";

const SAMPLE_TRACE: ToolTraceItem[] = [
  {
    id: "t1",
    toolName: "get_low_stock_ingredients",
    safetyLevel: "READ_ONLY",
    status: "SUCCESS",
    durationMs: 18,
    summary: "Identified ingredients below reorder threshold for UI trace demonstration.",
  },
  {
    id: "t2",
    toolName: "forecast_meal_window_demand",
    safetyLevel: "READ_ONLY",
    status: "SUCCESS",
    durationMs: 64,
    summary: "Projected lunch demand component preview for Masala Dosa & Veg Thali.",
  },
  {
    id: "t3",
    toolName: "stage_restock_recommendation",
    safetyLevel: "APPROVAL_REQUIRED",
    status: "STAGED",
    durationMs: 12,
    summary: "Action paused safely pending explicit administrator approval.",
  },
];

const INITIAL_RECS: RecommendationCardModel[] = [
  {
    id: "r1",
    title: "Restock Fresh Paneer (+10 kg)",
    category: "Inventory Intelligence",
    rationale: "Component preview demonstrating evidence-backed approval card before Phase 7 wiring.",
    impactLabel: "Prevents projected lunch stock-out",
    status: "PENDING_APPROVAL",
    priority: "HIGH",
  },
  {
    id: "r2",
    title: "Adjust Masala Dosa prep batch to 42",
    category: "Food Preparation",
    rationale: "Illustrates how over-prep reductions appear for human-in-the-loop authorization.",
    impactLabel: "Est. waste reduction: 14%",
    status: "PENDING_APPROVAL",
    priority: "MEDIUM",
  },
];

export function AIControlCenterPreviewPage() {
  const { toast } = useToast();
  const [recs, setRecs] = useState<RecommendationCardModel[]>(INITIAL_RECS);

  const handleDecision = (id: string, next: "APPROVED" | "REJECTED") => {
    setRecs((prev) => prev.map((r) => (r.id === id ? { ...r, status: next } : r)));
    toast({
      title: `Preview: ${next === "APPROVED" ? "Approved" : "Rejected"}`,
      description: "Live backend tool execution & verification connect in Phase 7.",
      variant: next === "APPROVED" ? "success" : "warning",
    });
  };

  return (
    <div className="space-y-6">
      {/* Dedicated Dark AI Command Header */}
      <section className="ai-grid-bg overflow-hidden rounded-3xl p-6 text-cream-light shadow-card sm:p-8">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-2">
            <Badge variant="ai-live">
              <Sparkles className="h-3.5 w-3.5 text-amber-harvest" />
              AI Control Center · Design Preview
            </Badge>
            <h1 className="font-display text-2xl font-extrabold sm:text-3xl">
              SmartCanteen Intelligent Manager
            </h1>
            <p className="max-w-2xl text-sm text-cream-light/75">
              Dedicated dark command surface for monitoring autonomous scheduled jobs, tool execution
              traces, safety gates, and human-in-the-loop approvals. Sample preview data shown until
              Phase 6 &amp; Phase 7 connect the live orchestrator.
            </p>
          </div>
          <div className="inline-flex items-center gap-2 rounded-xl border border-amber-harvest/35 bg-amber-harvest/10 px-3.5 py-2 text-xs font-semibold text-amber-harvest">
            <ShieldAlert className="h-4 w-4" />
            Paid orders never auto-cancelled
          </div>
        </div>

        <div className="mt-6">
          <AgentHealthIndicator mode="Deterministic Fallback (Ready)" status="IDLE" lastRunLabel="Phase 7" />
        </div>

        <div className="mt-6">
          <p className="mb-3 text-xs font-bold uppercase tracking-[0.14em] text-sage-light">
            Tool Execution Trace Component
          </p>
          <ToolExecutionTimeline items={SAMPLE_TRACE} />
        </div>
      </section>

      {/* Human-in-the-Loop Recommendation Cards */}
      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="font-display text-xl font-extrabold text-forest">
              Human-in-the-Loop Approval Cards
            </h2>
            <p className="text-sm text-charcoal-muted">
              Click Approve or Reject to preview state transitions (client-side preview only).
            </p>
          </div>
        </div>
        <div className="grid gap-4 lg:grid-cols-2">
          {recs.map((rec) => (
            <RecommendationApprovalCard
              key={rec.id}
              rec={rec}
              onApprove={(id) => handleDecision(id, "APPROVED")}
              onReject={(id) => handleDecision(id, "REJECTED")}
            />
          ))}
        </div>
      </section>
    </div>
  );
}
