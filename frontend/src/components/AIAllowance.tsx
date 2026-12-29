import type { AIUsage } from "../api/types";
import { parseDay } from "../lib/dates";

function resetDay(iso: string): string {
  return parseDay(iso).toLocaleDateString(undefined, { month: "long", day: "numeric" });
}

/**
 * How much of this month's AI allowance is left. Shows nothing while real AI
 * is off: every reply is then already labelled as offline guidance.
 */
export default function AIAllowance({ usage }: { usage: AIUsage | null }) {
  if (!usage || !usage.ai_on) return null;
  const reset = resetDay(usage.resets_on);
  if (usage.paused_for_everyone) {
    return (
      <p className="ai-allowance ai-allowance--out" role="status">
        The AI is paused for everyone until {reset} because this month's spending limit was reached. Replies are the
        built-in offline guidance until then.
      </p>
    );
  }
  if (usage.remaining === 0) {
    return (
      <p className="ai-allowance ai-allowance--out" role="status">
        You've used all {usage.limit} of your AI requests for this month. Replies are the built-in offline guidance
        until {reset}.
      </p>
    );
  }
  return (
    <p className="ai-allowance faint" role="status">
      AI requests this month: {usage.used} of {usage.limit}
      {usage.remaining <= 5 ? ` (${usage.remaining} left)` : ""} · resets {reset}
    </p>
  );
}
