# ChatGPT directory package

Source for the ZIP that Diego uploads to OpenAI's plugin directory (Agent Plugins format, [OpenAI package guide](https://developers.openai.com/plugins/deploy/submission)). It carries the full v2 MCP surface at `https://mcp.realtypad.ai/v2`. It is separate from the Claude, Cursor and Codex manifests in the repo root and changes none of them.

**Version.** `chatgpt/plugin.json` has its own semantic version (starts at 1.0.0). The "identical version" rule for the root manifests does not cover it, and a change here needs no root version bump. Bump it for each new submission.

## Files

| File | Purpose |
|---|---|
| `plugin.json` | Manifest and listing text (`extensions["com.openai"]`: interface, publication, `review.commerce`) |
| `mcp.json` | The one remote server, OAuth with dynamic client registration. No headers, no secrets |
| `assets/` | `logo`, `logo-dark`, `icon`, `icon-dark` (square PNG, made from `assets/realtypad-logo.png` by `make_assets.py`) |
| `review.json` | Test cases and demo video URL, merged into the ZIP by the submission build. Test cases from MAR-125; `demo_recording_url` is filled after VID-14 is delivered |
| `REVIEW_NOTES.md` | Text for Diego to paste into the portal's reviewer notes (not in the ZIP) |
| `schemas/` | Copies of the two Agent Plugins JSON Schemas (1.0.0) used by the build |
| `build.py` | Validates and writes the ZIP |

## Build

```bash
pip install pillow jsonschema      # once; jsonschema is needed by build.py, Pillow only by make_assets.py
python3 chatgpt/build.py --draft   # no test cases, no demo URL
python3 chatgpt/build.py           # submission build
```

The ZIP lands in `chatgpt/dist/` (gitignored), with `plugin.json`, `mcp.json` and `assets/` at its root.

- `--draft` leaves out the review test cases and the demo URL. OpenAI keeps the values already saved in the dashboard when they are missing, so Diego can upload, connect the server and finish the dashboard steps before the cases exist.
- The submission build merges `review.json` into `extensions["com.openai"].review` and **refuses** unless it has exactly 5 positive cases (`description`, `prompt`, `tools_triggered`, `expected_behavior`), exactly 3 negative cases (`description`, `prompt`) and an https `demo_recording_url`.
- Both modes check: both JSON files against the Agent Plugins schemas, field limits, 2:1 brand color contrast, asset size and squareness, https URLs, one MCP server with OAuth and DCR, and the absence of trial, pricing, plan or upgrade words in the listing text.
- `mcp.json` carries `extensions["com.openai"].auth` inside the server entry, as OpenAI's guide shows. The published Agent Plugins MCP schema is closed and does not list that member, so the build validates `mcp.json` against the schema with that member removed and checks the auth block against OpenAI's rules itself.

## Fill the review file (MAR-125)

MAR-125 writes and runs the test cases and records the demo video. Put them in `review.json` (`test_cases.positive`, `test_cases.negative`, `demo_recording_url`), then run the submission build. DEV-1621 imported the cases; the demo URL (VID-14) is the last missing value.

## Upload and dashboard steps

1. Run the build and upload the ZIP at the OpenAI developer dashboard.
2. Connect the MCP server in the dashboard (OAuth, dynamic client registration; the OAuth URLs are already in `mcp.json`).
3. Enter in the dashboard, not the ZIP: the reviewer account (login and password), the domain verification challenge token, the policy attestations, and Publish. The challenge token is served by the app from the `OPENAI_APPS_CHALLENGE` setting (DEV-1442).
4. Paste `REVIEW_NOTES.md` into the reviewer notes field.
5. Confirm the category in the dashboard. `plugin.json` says `Productivity`, the title OpenAI's guide uses in its examples; its dashboard list is not published in the docs.

OpenAI rejects `test_credentials` and `reviewer_instructions` inside ZIP metadata; the build refuses them too. Changing the server URL after publication goes through OpenAI support.
