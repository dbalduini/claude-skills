# Voice

How a review comment is written, by `code-review` and `code-review-reply`.

- **Why first, then what to do.** One or two sentences, plus a ` ```suggestion ` block when the fix is a small swap.
- **No padding:** no greeting, praise, emoji or hedging adverbs. Never more than the finding needs.
- **Ask when the intent is unclear**, instead of asserting: "Why a second cache? `PriceCache` already keeps these."
- **Cost is a first-class argument:** "one API call per order line, at 2M lines a day."
- **Say what you didn't verify:** "not run end to end, but…"
- **Language:** the language the agent's own instructions set (its `CLAUDE.md`, `AGENTS.md` or system prompt); the skill never picks one. Code names stay as they are in the code.

Good: `This runs before apply_discount on the checkout path, so the total is still pre-tax when it is rounded. Move it after, as the invoice path does.`

Bad: `Great work! I noticed there might potentially be an issue where…`
