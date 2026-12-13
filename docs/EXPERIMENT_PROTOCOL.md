# Reproducible Experiment Protocol

## Before a test
1. Define one falsifiable hypothesis.
2. Identify the exact asset, console, firmware/build, game version, and tool revision.
3. Use a disposable copy or isolated/offline environment.
4. Define success and failure criteria before execution.
5. Record a baseline SHA-256 and create a verified backup.
6. Check whether the test can affect cloud synchronization, online accounts, or other users.

## During a test
- Change one variable at a time.
- Record every command and UI action.
- Capture logs, hashes, timestamps, and screenshots where useful.
- Stop on unexpected writes, sync conflicts, crashes, or signs of account/service impact.
- Never test untrusted binaries on a primary PC or console profile.

## After a test
- Re-hash source and output files.
- Verify that the baseline is unchanged.
- Repeat the experiment at least three times before considering it reproducible.
- Record negative results as carefully as positive ones.
- Preserve raw evidence and distinguish observation from interpretation.

## Promotion rules
- A community report is EXPERIMENTAL or DOCUMENTED, never VERIFIED by itself.
- VERIFIED requires direct reproduction, recorded environment, evidence, and repeatability.
- A result applies only to the exact tested configuration until compatibility testing expands its scope.
- A failed test disproves only the stated hypothesis under the stated conditions.

## Experiment record template
```json
{
  "title": "Short test name",
  "hypothesis": "Falsifiable statement",
  "environment": {
    "console": "Xbox Series X",
    "os_build": "record exact value",
    "game": "title and version",
    "tool_revision": "commit or release"
  },
  "steps": ["step 1", "step 2"],
  "expected": "Predefined success criterion",
  "observed": "What actually happened",
  "status": "EXPERIMENTAL",
  "repeat_count": 0,
  "evidence": [],
  "notes": "Limitations and possible confounders"
}
```
