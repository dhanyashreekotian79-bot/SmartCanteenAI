import { motion } from "framer-motion";
import { Activity, CheckCircle2, Clock, ShieldCheck, Wrench, XCircle } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { StatusBadge } from "@/components/shared/StatusBadges";
import { cn } from "@/lib/utils";

export function AgentHealthIndicator({
  name = "SmartCanteen Intelligent Manager",
  mode,
  status,
  lastRunLabel,
}: {
  name?: string;
  mode: string;
  status: "ONLINE" | "IDLE" | "DEGRADED";
  lastRunLabel: string;
}) {
  const pulseColor = status === "ONLINE" ? "bg-sage-light" : status === "IDLE" ? "bg-amber-harvest" : "bg-danger";
  const modeLabel =
    mode === "DETERMINISTIC_FALLBACK" ? "Smart Offline Mode" : mode === "LLM" ? "AI Mode" : mode;
  return (
    <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-sage/30 bg-white/5 p-4 backdrop-blur-sm">
      <div className="flex items-center gap-3.5">
        <div className="relative flex h-11 w-11 items-center justify-center rounded-xl bg-sage/20 text-amber-harvest">
          <Activity className="h-5 w-5" />
          <span className={cn("absolute -right-0.5 -top-0.5 h-3 w-3 rounded-full ring-2 ring-forest-deep", pulseColor)} />
        </div>
        <div>
          <p className="font-display text-sm font-bold text-cream-light">{name}</p>
          <p className="mt-0.5 text-xs text-sage-light">
            Mode: <span className="font-semibold text-cream-light">{modeLabel}</span> · Last check {lastRunLabel}
          </p>
        </div>
      </div>
      <Badge variant="ai-live">
        <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-sage-light" />
        {status}
      </Badge>
    </div>
  );
}

export interface ToolTraceItem {
  id: string;
  toolName: string;
  safetyLevel: "READ_ONLY" | "ADVISORY_WRITE" | "APPROVAL_REQUIRED";
  status: "SUCCESS" | "STAGED" | "FAILED";
  durationMs: number;
  summary: string;
}

export function ToolExecutionTimeline({ items }: { items: ToolTraceItem[] }) {
  return (
    <div className="space-y-3">
      {items.map((step, idx) => (
        <motion.div
          key={step.id}
          initial={{ opacity: 0, x: -8 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ delay: idx * 0.05 }}
          className="flex items-start gap-3 rounded-xl border border-white/10 bg-white/[0.04] p-3.5"
        >
          <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-sage/15 text-amber-harvest">
            <Wrench className="h-3.5 w-3.5" />
          </div>
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <code className="text-xs font-semibold text-cream-light">{step.toolName}</code>
              <div className="flex items-center gap-2">
                <span className="inline-flex items-center gap-1 text-[11px] text-sage-light tabular-nums">
                  <Clock className="h-3 w-3" />
                  {step.durationMs}ms
                </span>
                <span
                  className={cn(
                    "rounded-full px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider",
                    step.safetyLevel === "APPROVAL_REQUIRED"
                      ? "bg-amber-harvest/20 text-amber-harvest border border-amber-harvest/40"
                      : "bg-sage/20 text-sage-light border border-sage/30"
                  )}
                >
                  {step.safetyLevel.replace("_", " ")}
                </span>
              </div>
            </div>
            <p className="mt-1 text-xs text-cream-light/75">{step.summary}</p>
          </div>
        </motion.div>
      ))}
    </div>
  );
}

export interface RecommendationCardModel {
  id: string;
  title: string;
  category: string;
  rationale: string;
  impactLabel: string;
  status: "PENDING_APPROVAL" | "APPROVED" | "REJECTED";
  priority: "HIGH" | "MEDIUM" | "CRITICAL";
}

export function RecommendationApprovalCard({
  rec,
  onApprove,
  onReject,
}: {
  rec: RecommendationCardModel;
  onApprove?: (id: string) => void;
  onReject?: (id: string) => void;
}) {
  return (
    <div className="rounded-2xl border border-cream-border bg-white p-5 shadow-panel transition-shadow hover:shadow-soft">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Badge variant="amber">
            <ShieldCheck className="h-3 w-3" />
            {rec.category}
          </Badge>
          <StatusBadge status={rec.priority} />
        </div>
        <StatusBadge status={rec.status} />
      </div>

      <h4 className="mt-3 font-display text-base font-bold text-forest">{rec.title}</h4>
      <p className="mt-1.5 text-sm leading-relaxed text-charcoal-muted">{rec.rationale}</p>

      <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-cream-border/70 pt-3.5">
        <span className="text-xs font-semibold text-sage-dark">{rec.impactLabel}</span>
        {rec.status === "PENDING_APPROVAL" && (onApprove || onReject) && (
          <div className="flex items-center gap-2">
            {onReject && (
              <Button variant="outline" size="sm" onClick={() => onReject(rec.id)}>
                <XCircle className="h-3.5 w-3.5" />
                Reject
              </Button>
            )}
            {onApprove && (
              <Button variant="default" size="sm" onClick={() => onApprove(rec.id)}>
                <CheckCircle2 className="h-3.5 w-3.5" />
                Approve
              </Button>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
