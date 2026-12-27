import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Bot, Send, Sparkles, Wrench } from "lucide-react";
import { FoodCard } from "@/components/student/FoodCard";
import { FoodDetailModal } from "@/components/student/FoodDetailModal";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useCart } from "@/context/CartContext";
import { api, ApiError } from "@/services/api";
import { cn } from "@/lib/utils";
import type { AssistantToolUsed, FoodItem } from "@/types/api";

interface ChatTurn {
  id: string;
  role: "USER" | "ASSISTANT";
  content: string;
  toolsUsed?: AssistantToolUsed[];
  suggestedItems?: FoodItem[];
}

const QUICK_PROMPTS = [
  "What food is available today?",
  "What can I eat under ₹50?",
  "Suggest a breakfast item",
  "What is my order status?",
  "Which snacks are available?",
  "How long will my order take?",
];

export function StudentAssistantPage() {
  const { addItem } = useCart();
  const [sessionId, setSessionId] = useState<string | undefined>(undefined);
  const [input, setInput] = useState("");
  const [detailId, setDetailId] = useState<number | null>(null);
  const [turns, setTurns] = useState<ChatTurn[]>([
    {
      id: "welcome",
      role: "ASSISTANT",
      content:
        "Hi! I'm your SmartCanteen AI food assistant. I run live read-only tools against today's menu and your own orders — ask me about budget picks, categories, availability, or wait times!",
    },
  ]);

  const chatMutation = useMutation({
    mutationFn: (message: string) => api.assistantChat({ message, session_id: sessionId }),
    onSuccess: (res) => {
      setSessionId(res.session_id);
      setTurns((prev) => [
        ...prev,
        {
          id: `a-${res.run_id}`,
          role: "ASSISTANT",
          content: res.reply,
          toolsUsed: res.tools_used,
          suggestedItems: res.suggested_items,
        },
      ]);
    },
    onError: (err) => {
      setTurns((prev) => [
        ...prev,
        {
          id: `err-${Date.now()}`,
          role: "ASSISTANT",
          content: err instanceof ApiError ? err.message : "Sorry, I couldn't reach the canteen assistant.",
        },
      ]);
    },
  });

  const sendMessage = (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || chatMutation.isPending) return;
    setTurns((prev) => [...prev, { id: `u-${Date.now()}`, role: "USER", content: trimmed }]);
    setInput("");
    chatMutation.mutate(trimmed);
  };

  return (
    <div className="space-y-6">
      <div className="ai-grid-bg rounded-3xl p-6 text-cream-light shadow-card sm:p-7">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-sage/25 text-amber-harvest">
              <Bot className="h-6 w-6" />
            </div>
            <div>
              <h1 className="font-display text-2xl font-extrabold">AI Food Assistant</h1>
              <p className="text-xs text-sage-light">
                Connected to registered read-only backend tools · Scoped strictly to your own orders
              </p>
            </div>
          </div>
          <Badge variant="ai-live">
            <Sparkles className="h-3 w-3 text-amber-harvest" />
            Live DB Grounded
          </Badge>
        </div>

        <div className="mt-5 flex flex-wrap gap-2">
          {QUICK_PROMPTS.map((q) => (
            <button
              key={q}
              type="button"
              onClick={() => sendMessage(q)}
              className="rounded-full border border-white/15 bg-white/10 px-3.5 py-1.5 text-xs font-medium text-cream-light transition-colors hover:bg-sage/30"
            >
              {q}
            </button>
          ))}
        </div>
      </div>

      {/* Chat Transcript */}
      <div className="space-y-4 rounded-3xl border border-cream-border bg-white p-5 shadow-panel">
        <div className="max-h-[540px] space-y-5 overflow-y-auto pr-1">
          {turns.map((turn) => (
            <div key={turn.id} className={cn("flex flex-col", turn.role === "USER" ? "items-end" : "items-start")}>
              <div
                className={cn(
                  "max-w-2xl rounded-2xl px-4 py-3 text-sm leading-relaxed",
                  turn.role === "USER"
                    ? "bg-forest text-cream-light"
                    : "border border-cream-border bg-cream-light text-charcoal"
                )}
              >
                {turn.content.replace(/\*\*/g, "")}
              </div>

              {turn.toolsUsed && turn.toolsUsed.length > 0 && (
                <div className="mt-1.5 flex flex-wrap gap-1.5">
                  {turn.toolsUsed.map((tool, i) => (
                    <span
                      key={`${turn.id}-t-${i}`}
                      className="inline-flex items-center gap-1 rounded-full bg-sage-tint px-2.5 py-0.5 text-[10px] font-semibold text-forest tabular-nums"
                    >
                      <Wrench className="h-3 w-3 text-sage-dark" />
                      {tool.tool_name} · {tool.duration_ms}ms
                    </span>
                  ))}
                </div>
              )}

              {turn.suggestedItems && turn.suggestedItems.length > 0 && (
                <div className="mt-3 grid w-full gap-4 sm:grid-cols-2 lg:grid-cols-3">
                  {turn.suggestedItems.map((item) => (
                    <FoodCard
                      key={item.id}
                      item={item}
                      onSelect={(f) => setDetailId(f.id)}
                      onAdd={(f) => void addItem(f.id, f.name, 1)}
                    />
                  ))}
                </div>
              )}
            </div>
          ))}

          {chatMutation.isPending && (
            <div className="inline-flex items-center gap-2 rounded-2xl bg-cream px-4 py-2.5 text-xs font-medium text-charcoal-muted">
              <Sparkles className="h-3.5 w-3.5 animate-pulse text-amber-deep" />
              Running live backend tool…
            </div>
          )}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendMessage(input);
          }}
          className="flex gap-2 border-t border-cream-border pt-4"
        >
          <Input
            placeholder="Ask about available food, budget meals, breakfast, or your order…"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            className="h-11 rounded-full"
          />
          <Button type="submit" size="lg" className="h-11 rounded-full px-6" disabled={chatMutation.isPending}>
            <Send className="h-4 w-4" />
            Send
          </Button>
        </form>
      </div>

      <FoodDetailModal foodItemId={detailId} open={detailId !== null} onOpenChange={(o) => !o && setDetailId(null)} />
    </div>
  );
}
