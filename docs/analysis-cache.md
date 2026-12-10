# Analysis cache

Problem: ask three AI chats "analyze the code flow and data display logic of menu X" and you get
three `report.md` files, three times the tokens, and answers that drift apart.

Solution: **one canonical analysis per subject**, shared by every agent and checked for freshness
before reuse.

```text
find  ──► use_cached          answer from the saved TL;DR (no source reading, no new file)
      ├─► update_incremental  re-read only the sources that changed, update, save a new version
      └─► analyze_new         analyze once, save once
```

## Commands

```bash
arr analysis find  --query "menu X display flow" --json
arr analysis check --subject menu-x-display --json              # add --online to verify web links
arr analysis save  --module menu --subject menu-x-display --title "Menu X display flow" \
  --source src/Menu/XController.cs --source docs/menu-x-spec.pdf --source https://wiki.example.com/menu-x \
  --body-file /tmp/body.md --json
arr analysis list --json
arr analysis index --json
```

Saving with `--base-version N` fails with `VERSION_CONFLICT` if someone else saved in the meantime.

## Where things live

| What | Where |
|---|---|
| Analysis | `.requirement-router/governance/.doc/modules/<module>/<subject>.md` |
| Source fingerprints | `<subject>.sources.json` next to it |
| Index | `.requirement-router/governance/.doc/modules/_index.md` |

Sources are **referenced, never copied**: code and documents stay where they are, web links stay on the web.
Commit `.requirement-router/governance/.doc/` so teammates share the analyses.

## How freshness is decided

| Source | Fingerprint | Stale when |
|---|---|---|
| Code | Git blob id (sha256 outside a Git work tree) | content changed or file deleted; the delta shows the changed lines |
| Documents (`.docx`, `.pdf`, `.xlsx`, ...) | sha256 of the bytes | bytes changed or file deleted |
| Web links | time-to-live (default 30 days); with `--online`, ETag / hash | older than TTL or remote changed |

Network access is opt-in (`--online`, `--fetch-urls`), `GET` only, public hosts only. Never list secret files
or URLs containing credentials as sources.

## For agents

Rules for agents (list every dependency as a source, add aliases, TL;DR layout):
[skills/requirement-router/references/analysis-cache.md](../skills/requirement-router/references/analysis-cache.md).
