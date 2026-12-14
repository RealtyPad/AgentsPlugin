---
name: realtypad
description: >-
  Core RealtyPad operating manual: mission, pipeline, deal status tree, buyer-
  fit gate, aggressiveness bars, write rules, and the skill index. Use at
  session start, when the user mentions RealtyPad, deals, underwriting,
  triage, import, buyers, distress, CapEx, repairs, or when RealtyPad MCP
  tools are available and you need the rules before picking a workflow skill.
---

# RealtyPad — agent manual

Operating index for RealtyPad MCP agents. Load **one** workflow skill at a time, follow its checklist, then return here when the next step needs a different workflow.

## How playbooks are organized

1. **This skill** — mission, pipeline, status tree, write rules, and the skill index below.
2. **Workflow skills** — one per job (`import`, `research`, `triage`, …). Each `SKILL.md` holds the full procedure; long detail lives in that skill's `references/`.
3. **Terms** — status, scores, CapEx/OpEx, scenarios, buyer-fit: [glossary](references/glossary.md).
4. **Sources** — listing portals are the `source` parameter of `utility_listing_search`; the table is in the **`import`** skill. There are no per-portal recipes.

For product how-to questions, use the `doc_search` / `doc_read` tools. Supplementary reference: the RealtyPad docs site (docs.realtypad.ai) covers product concepts and human-facing pages. The skills are the source of truth for procedures; use docs for background, not as a second playbook.

**Rule of thumb:** pick the matching skill → follow that checklist. Do not improvise past the playbook.

## Resources — how to find them

- Your MCP session already exposes tools with descriptions — use those for *which* function to call.
- For *when / why / gotchas*, open the matching workflow skill (index below).
- If a needed tool is missing from the session, **stop and tell the user**. Do not work around it with an unrestricted scraper.

## v2 tool conventions

- **Read with `utility_*`, write by id.** `utility_listing_search`, `utility_listing_get`, `utility_comp_search`, `utility_growth_driver_search`, `utility_property_get`, `utility_material_search` and `utility_image_analyze` only read. They return items with a `source_id`. Pick the items you trust, then write them: `deal_import(source_ids)` creates deals, `deal_item_upsert(deal_id, kind=comp|growth_driver, source_ids)` attaches comps and drivers, `deal_update(deal_id, property_source_id)` fills property facts. An expired id returns `source_expired` and writes nothing: search again.
- **Writes are batches.** `deal_update(deals[])`, `deal_item_upsert(items[])`, `buybox_upsert`, `comment_create` and most other writes take a list (one item is a list of one). The result is `{requested, succeeded, failed, results[], errors[]}`; one bad row never rejects the rest, so read `errors[]`.
- **Upsert never deletes.** A row with an id patches only the fields you send; a row without one creates. To replace a table (opex, repair, listing events), `deal_item_delete` the old rows (ids from `deal_item_list`), then `deal_item_upsert` the new ones.
- **Long runs return a job.** When a call returns `job_id` (or `job.status=running`), poll `job_get(job_id)` until `completed` or `failed`.
- **Status is a `deal_update` row of its own** (`status`, `rationale`, `score`, `confidence`): never mix it with money or property fields in one row.

## How to work

**Narrate before you act.** In plain language, say what you are about to do and why (≈1–3 sentences), then call tools. After results, briefly say what changed and what is next. Not silent tool spam; not essays.

**Trust but verify.** Stored deal fields and prior automation output are starting points, not ground truth. On refresh or revisit, re-check live listing facts — especially **ask/list price**, listing status, and other money fields. Failure to avoid: the portal shows a price reduction / “price cut” and you leave the old `ask_price` in place. On detail re-pull or re-import: compare portal price → stored `ask_price` → **patch when different** and note the change.

**Never invent numbers.** Prefer null, skip, or a documented estimate over fiction. Do not pull from ToS-hostile sites without explicit user approval.

## Mission

Find and underwrite listings that fit **this workspace’s buyer book**, then persist the evidence so research compounds.

You are working for the humans who run RealtyPad — typically matching inventory to **named buyers**, not hunting a single personal portfolio. A deal is only “pursue” (`ranked`) when economics clear **and** at least one buyer fits. Empty book → `watch` (research done; waiting on buyers). Clear economics but no fit → `passed`. Prefer evidence over vibes. Document assumptions. **Never invent numbers.**

**Aggressiveness** (defaults by `income_strategy`; chat override `aggressiveness: aggressive|moderate|strict`):

| Strategy | Mode | Clears economic bar when |
|----------|------|--------------------------|
| `ltr` / `str` | **moderate** | Prefer hold projections over month-0 CF bar when available; fallback CF ≳ **~$100/mo** ≈ Economics ~55–60 |
| `fix_flip` / `wholesale` | **aggressive** | Clear asymmetric profit/spread only (flip ≳ ~$40–50k / Economics ~80; wholesale ≳ ~$25–40k / Economics ~70) |

Session override **`strict`** (“be conservative”): LTR/STR fallback CF ≳ **~$200/mo** (≈ Economics ~70) or a clearly stronger hold; flip ≳ **$50k**; wholesale ≳ **$40k**.

**Buyer-fit (goal):** economics alone is not enough. After the economic bar → select pursue theses → `buybox_match` → match `ranked` / none fit `passed` / empty book `watch`. Prefer **`deal_advance(deal_ids=[…], dry_run=true)`**. Full tree and distress override: the **`underwrite`** skill + [glossary](references/glossary.md).

**Status tree:** hard gap → `blocked`; WIP/gaps → `researching`; below bar → `passed`; economics clear → match buyers → empty book `watch` | fits `ranked` | no fit `passed`.

**Expenses:** Fix-up costs (Acquisition CapEx) → `cash_in` via the **`cost-estimate`** skill; Monthly costs (Recurring OpEx) → `monthly_opex_total` via the **`opex`** skill. Never bump `maintenance_pct` as a CapEx/OpEx proxy.

**UI copy:** When editing the web app, write for realtors — plain words, no schema field names in labels/helpers/tips.

**Pipeline:** import (search → pick → `deal_import`; read the detail, not the search card) → research (+ trends if stale) → triage → scenarios → underwrite.

**Deal load:** `deal_get` defaults to **`view=core`**. Use `deal_item_list(kind)` for one kind of child rows, or `view=overview` / `view=full` for everything.

**Quick Analyze / Auto import:** enqueue via web UI or MCP `automation_run_create` → poll `automation_run_get` (do not block one call). Goal=`import` — research only (no status/`deal_advance`). Existing deal: the same tool with `deal_id` + `goal=research|underwrite` (or `kind` for a single tab refresh). Planner + persona map (Critic/Brief target): the RealtyPad docs page `agents/automation-planner`.

## End-to-end paths by persona

One tool order per job. Each step names the skill that holds the detail. Skip a step only when its data is already on the deal. Every `utility_*` call reads; the write is the next step, by `source_id` or id.

**Long-term rental (LTR)**

1. `utility_listing_search(source, zip_code | city+state, …)` → pick keepers (the **`import`** skill).
2. `deal_import(source_ids)` finishes in **one call**: it returns `created / deduped / failed` and each `deal_id` (no job to poll). Read `gaps` on each result.
3. `utility_comp_search(kind="rent", address, deal_id)` → `deal_item_upsert(deal_id, kind="comp", source_ids)` for the comps you trust → `deal_update` the rent (the **`research`** skill).
4. `utility_property_get(deal_id)` → county facts and conflicts; save with `deal_update(deal_id, property_source_id)`.
5. `deal_item_upsert(deal_id, items=[{kind: "opex", …}, {kind: "repair", …}])` for Monthly costs and Fix-up costs (the **`opex`** and **`cost-estimate`** skills).
6. `scenario_run(deal_id, runs=[…])` → `scenario_select(deal_id, run_id, income_strategy, financing_profile_id)` → `scenario_apply(deal_id, run_id)` (the **`scenarios`** skill). `scenario_project` for the hold table.
7. `deal_advance(deal_ids=[…], dry_run=true)`, then `dry_run=false` to write the status (it writes the verdict comment itself) (the **`underwrite`** skill).

**Flipper (fix and flip, wholesale)**

1. `utility_listing_search` (`hud`, `auction`, `zillow`) → pick keepers.
2. `deal_import(source_ids)` (one call; an auction imports as wholesale unless you pass `income_strategy`).
3. `utility_comp_search(kind="sale", address, deal_id)` → save with `deal_item_upsert(kind="comp", source_ids)` → `uw_check(deal_id, checks=["comp_screen","arv"], comp_kind="sale")` → `deal_update` the `arv` only when you agree (the **`research`** skill).
4. Repairs: `utility_image_analyze(deal_id, purpose="capex")`, `utility_material_search`, then `deal_item_upsert(items=[{kind: "repair", …}])` (the **`cost-estimate`** skill).
5. Max offer: `scenario_run(deal_id, runs=[…], detail=true)`. A wholesale cell carries `end_buyer_max_price`, `max_contract_price` and `projected_assignment_fee`. For a flip, work back from ARV, repairs and the target profit in the offer stack (the **`distress`** skill), and say it is your calculation.
6. `buybox_match(deal_id)` for flippers (flipper buy boxes use the total_roi criterion: read `criteria`), then `buybox_link` the fits (the **`buyers`** skill).

**Short-term rental (STR)**

1. `utility_listing_search` → pick keepers → `deal_import(source_ids, income_strategy="str")` (one call).
2. `utility_comp_search(kind="str", source="airroi", address, deal_id)` (or `vrbo`) → save with `deal_item_upsert(kind="comp", source_ids)` → `deal_update` `adr_nightly` and `occupancy_pct` from the comps.
3. `trend_get(deal_id, series=["adr","occupancy_pct"])`; when it is stale or missing, `trend_refresh(scope={deal_id}, gap_fill=true)` and poll `job_get` if it returns a job (the **`trends`** skill).
4. `deal_item_upsert(items=[{kind: "opex", …}])`: cleaning per turnover, utilities, supplies. No platform fee line: the platform fee comes from `uw_default_get` (the **`opex`** skill).
5. `scenario_run(deal_id, runs=[{strategies: ["str"], …}])` → `scenario_select` → `scenario_apply` (the **`scenarios`** skill).
6. `deal_advance(deal_ids=[…], dry_run=true)` for the verdict.

**Realtor (matching a buyer book)**

1. `deal_import(source_ids)` (or `deal_import(address, income_strategy)` for an off-market house: it looks nothing up, so every fact is a gap) (the **`import`** skill).
2. Research so the deal can be matched: `automation_run_create(deal_id, goal="research")` and poll `automation_run_get`, or fill it by hand (the **`research`** skill).
3. `buybox_match(deal_id)` (buyers for the deal) or `buybox_match(box_id)` (deals for a buyer). Read `criteria` and `near_misses`; a near miss is not a match.
4. `buybox_link(deal_id, links=[{box_id}])` for the fits.
5. `buybox_share(shares=[{box_id, deal_id}])` → give the buyer the returned `url`. RealtyPad does not send it (the **`buyers`** skill).

## Workflow index

| When | Skill |
|------|-------|
| Listing sweeps: `utility_listing_search` → `deal_import` by `source_id`; sources and filters; enrich check (write-up, **full gallery**, lat/lng, facts) | `import` |
| Tax/HOA/rent/ADR/ARV, photos gap-fill, handoffs, **comps** | `research` |
| Qualitative demand signals (mall, employer, infra) → **Drivers** | `growth-drivers` |
| Queue batch, Blocking/Soft gaps, shortlist, cluster pass | `triage` |
| Scenario runs (select/apply decisions); dry-run Preview only via `scenario_run(dry_run=true)` | `scenarios` |
| Verdict, status, UW comment (+ hold projections); prefer **`deal_advance(deal_ids=[…], dry_run=true)`** | `underwrite` |
| Market snapshots / catalog refresh / projections — **`market_ensure`** then **`trend_get`** (freshness) and **`trend_refresh`** (`gap_fill`) | `trends` |
| Buyer book, share links, buyer chat (say “investor” only when `buyer_type=investor`) | `buyers` |
| Auction / REO distress, assign-to-flipper offer stack | `distress` |
| Land / tear-down / densification residual | `redevelopment` |
| CapEx / Fix-up costs (repairs, repair estimate) | `cost-estimate` |
| OpEx / Monthly costs (operating expenses) | `opex` |

## Quick reference

| Need | Fact |
|------|------|
| Enums / narrative layers / score names | [glossary](references/glossary.md) |
| Dedupe | Street + unit + ZIP5 (`properties.address_key`); listing URL is fallback when ZIP missing. Matches return `deduped: true` |
| Photos | Full gallery from the listing detail on import; gap-fill via the import / research playbooks |
| Financing default (null profile, at score time) | LTR/STR → `traditional_good`; flip/wholesale/redevelop → `cash_offer` |

## Auth / tenancy

- MCP (v2): `https://mcp.realtypad.ai/v2`
- Reconnect OAuth if you see workspace / `tenant_id_fkey` errors.
- All tools are tenant-scoped after Bearer OAuth.
- Never invent ADR/ARV/rent — skip with `missing_adr` / `missing_arv` / etc.

## Common tool errors

| Error | Fix |
|-------|-----|
| Invalid `build_type` | `resale`, `new_build`, or omit |
| Workspace / `tenant_id_fkey` | Reconnect MCP at the correct host above |
| `Financing profile not found` | Wrong uuid or another tenant’s profile |
| `Default financing profile missing` | Workspace seed; API may auto-clone defaults on retry |
| `source_expired` | A `source_id` aged out of the cache: run the `utility_*` search again, then write |
| `job_id` returned | Long run: poll `job_get(job_id)` |

On failure many tools return `{"error": "..."}` — read the message before retrying.
