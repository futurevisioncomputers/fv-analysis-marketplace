---
description: Write the cleaned data as one Looker Studio-ready table — dashboard columns and words, fee, certificate and stop-reason status, no personal data
argument-hint: [optional output path]
allowed-tools: Bash, Read
---

Export the current session for Looker Studio. Follow the `fv-dashboard-export`
skill for what to report; this command only runs it.

User input: `$ARGUMENTS`

1. **Run it:**

   ```bash
   python "${CLAUDE_PLUGIN_ROOT}/scripts/run_export.py" [--out <path>]
   ```

   The session must already be cleaned; if not, run `run_stage.py --stage
   clean` first, with every sheet the user wants joined.

2. **Report** the path, rows and columns, and the columns left out. Loading it
   into a Google Sheet is a separate step, only on the user's ask.
