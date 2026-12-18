---
name: route
description: Route a self-contained investigation from Mistral Vibe to an authorized external CLI or keep it local.
---

# Route a mission from Vibe

Keep the user's current model and thinking level. Keep small tasks, confidential
material and ZDR-restricted work in this session. Never delegate a received
mission or run the helper when QUOTA_ORCHESTRATOR_CHILD is 1.

For a substantial investigation, consider one external read-only mission only
when it preserves quality and the expected benefit outweighs coordination.
Respect provider restrictions. If authorization, the helper location or the
benefit is unclear, stay local. Never grant trust or change approval settings.

Resolve `../../scripts/delegate_external.py` from this skill's directory.
Use its absolute path from the mission's working directory. With Python 3.11+
run `python "<helper>" --candidates vibe`, adding applicable `--allow-provider`
and `--exclude-provider` flags. Discovery checks PATH and cooldowns only.
Choose an authorized candidate using its configured model or an explicitly
verified model. Never assume a model, effort, subscription or price.

Write one temporary UTF-8 mission with scope, facts, unknowns, requested
file:line evidence and a stop condition. Forbid edits and further delegation.
Run once, applying the same provider filters, and remove the temporary file
afterwards. Example for an authorized Codex installation:

```text
python "<helper>" codex "<mission>" --mode read --check-models --timeout 600 --allow-provider codex
```

Use only an `ok` response. Report the actual provider, known model and effort,
any fallback and failures. On timeout stop the chain. Verify cited evidence
and make the final decision in Vibe. Never route back to Vibe as a target.
