# Real AI: limits, spending cap and cost

Real AI is **off** until both `AI_PROVIDER=anthropic` and `ANTHROPIC_API_KEY`
are set on the API. Until then every reply is the built-in offline guidance,
labelled as such, and nothing is counted or spent.

## How the limits work

- **Per person:** each signed-in person gets `AI_STUDENT_MONTHLY_LIMIT` real AI
  requests per calendar month (default **40**). Every AI feature counts: the
  Research Assistant, the project interview, evaluation, question rewrites and
  the research plan. A failed call does not count.
- **Site-wide cap:** before each request the app adds this month's spend to the
  most that request could cost. If that would pass `AI_MONTHLY_BUDGET_USD`
  (default **$10**), the request is not sent.
- **Spend** is priced from the token counts the API reports back, and kept in
  the `ai_usage` table (who, which feature, model, tokens, cost). Deleting an
  account keeps its rows but removes the link to the person, so the month's
  total stays right.
- Months are calendar months in UTC, so they reset at 5 PM Arizona time on the
  last day of the month.

## What a student sees

- Under the Research Assistant's message box: "AI requests this month: 12 of
  40 · resets January 1". When five or fewer are left it adds "(3 left)".
- At their limit: "You've used all 40 of your AI requests for this month.
  Replies are the built-in offline guidance until January 1." Each reply after
  that carries the existing "Offline guidance" label.
- When the site-wide cap is reached: "The AI is paused for everyone until
  January 1 because this month's spending limit was reached."
- Nothing breaks: every feature keeps working on the offline engine.

## Estimated cost

Measured from this app's prompts: an assistant request sends about 3,000
tokens (instructions about 800, project context about 900, recent
conversation the rest) and gets back about 400. The longest possible request
is about 6,000 in and 1,600 out.

With the default model `claude-sonnet-4-6` ($3 in / $15 out per million
tokens): about **$0.015** a typical request, **$0.04** at most.

| Students | Typical month, everyone uses all 40 | Worst case | Suggested cap |
|---|---|---|---|
| 10 | $6 | $17 | $10 |
| 50 | $30 | $84 | $40 |
| 200 | $120 | $336 | $150 |

A question with something attached (a graph, a bookmark or a pasted passage)
sends more: a graph adds its summary and up to 60 rows, and a passage is at
most 8,000 characters. That's up to about 3,000 more tokens, so about **$0.025**
for such a request. It still counts as one request against the 40.

Most students won't use all 40, so real bills should be lower. The cap is the
hard ceiling either way. The project tools (interview, evaluation) send less
context but allow longer answers; they're within the same range.

Two requests at the same moment can both pass the check, so the cap can be
passed by at most a few cents.

## Turning it on (when you're ready)

1. Get a key at console.anthropic.com (API keys). Set a monthly spend limit
   there too, as a second safety net.
2. In Vercel: Project → Settings → Environment Variables. Add
   `ANTHROPIC_API_KEY` (mark it Sensitive), and set `AI_PROVIDER` to
   `anthropic`. Pick Preview first to try it on a preview.
3. Optionally set `AI_MONTHLY_BUDGET_USD` and `AI_STUDENT_MONTHLY_LIMIT`.
4. Redeploy so the new values take effect.

To turn it off again, set `AI_PROVIDER` back to `heuristic` and redeploy.
