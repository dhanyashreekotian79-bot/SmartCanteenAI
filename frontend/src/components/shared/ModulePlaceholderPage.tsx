import { Link } from "react-router-dom";
import { Construction } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

export function ModulePlaceholderPage({
  title,
  phaseLabel,
  description,
  backTo,
  backLabel = "Return to Overview",
}: {
  title: string;
  phaseLabel: string;
  description: string;
  backTo: string;
  backLabel?: string;
}) {
  return (
    <div className="flex min-h-[360px] flex-col items-center justify-center rounded-3xl border border-dashed border-cream-border bg-white/80 p-8 text-center">
      <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-sage-tint text-forest">
        <Construction className="h-7 w-7" />
      </div>
      <Badge variant="amber" className="mb-2">
        Scheduled for {phaseLabel}
      </Badge>
      <h2 className="font-display text-2xl font-extrabold text-forest">{title}</h2>
      <p className="mt-2 max-w-md text-sm leading-relaxed text-charcoal-muted">{description}</p>
      <Button asChild variant="outline" className="mt-6 rounded-full">
        <Link to={backTo}>{backLabel}</Link>
      </Button>
    </div>
  );
}
