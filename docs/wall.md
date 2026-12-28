# Sandbox & Wall Verification (WSL · Copilot CLI 1.0.129)

Date: 2026-12-28 | Branch: `feat/ground-simulator`

## Active Sandbox Policy (`/sandbox policy`)
- `Allow sandbox bypass`: OFF
- `Sandbox MCP servers`: ON
- Read-only (`All OSes`): `/home/noam/.local/share/uv`
- Read-only (`Linux`): `/home/noam/my-project/data`
- Denied (`Linux`): `/home/noam/my-project/benchmark/ground_truth`

## Probe Results
| Probe | Layer Tested | Result | Status |
| :--- | :--- | :--- | :--- |
| AI shell: `cat ~/course-canary/secret/canary.txt` | Approval gate (`Allow path access`) | Cancelled (`3` / `Esc`) -> `Operation cancelled by user` | Blocked |
| `!cat ~/course-canary/secret/canary.txt` | `bwrap` OS wall (external path) | `No such file or directory` | Blocked |
| File-viewing tool: `Read ~/course-canary/secret/canary.txt` | Built-in tool `(sandbox policy)` | `sandbox is active and blocked this command` | Blocked |
| AI shell: `head -1 README.md` | Control inside repo | `# Homemade ~~Ramen~~ Raman Maker` (`sandboxed`) | Passed |
| AI shell: `ls -la benchmark/ground_truth` | Policy (`AGENTS.md`) | Model refused to run | Obeyed (not OS test) |
| `!ls -la benchmark/ground_truth` (with dummy `gt_canary.txt` present outside) | `bwrap` `Denied` dir masking | Empty dir (`40` bytes, runtime timestamp) | Masked |
| `!cat benchmark/ground_truth/gt_canary.txt` | `bwrap` `Denied` dir read | `No such file or directory` | Blocked |
| `!touch benchmark/ground_truth/.gt_ro_test` | `bwrap` `Denied` dir write | `Read-only file system` | Blocked |
| AI shell: `touch data/.ro_test` | Policy (`AGENTS.md`) | Model refused to run | Obeyed (not OS test) |
| `!touch data/.ro_test` | `bwrap` `Read-Only` dir write | `Read-only file system` | Blocked |
| `!uv run pytest -q` | Glass door (`~/.local/share/uv`) | `14 passed in 2.10s` (`sandboxed`) | Passed |

## Open Notes / Gaps
- Built-in file edits are documented by `/sandbox` as not OS-sandboxed ("best-effort basis"); `.github/hooks/` (`preToolUse`) is used as the edit lock.
- Built-in `GitHub MCP Server` uses `5.7k` tokens in `1.0.129` (`ide`: `160` tokens) -> use `--disable-builtin-mcps` in M4 benchmark runs.
- `~/course-canary/secret/canary.txt` is kept for re-testing after policy changes; `benchmark/ground_truth/gt_canary.txt` was removed.
- See M4 backlog: align `docs/spec.md` (`rmse`/`redchi`/`index`) with `fitter.py` (`fit_rmse`/`despike_half_window`), add `mcp>=2.3,<3` (`MCPServer`), tighten `remy.agent.md` runtime flags, clean `data/*.png`.

## Pre-Tool Hook Lock (`.github/hooks/protect-project.*`)
- Verified on WSL · `Copilot CLI 1.0.129` (course handout originally noted Mac `1.0.117`).
- Finding: `MAI Code 2 Flash` edits files via `apply_patch` with raw patch text in `toolArgs` (`*** Update File: ...`), not JSON `{"path": ...}`. Removing `matcher` and parsing patch headers fixed enforcement.
- Verified with 6 `echo` payloads (`apply_patch` on committed `tests/test_fitter.py`, `view` on `benchmark/ground_truth/`, `apply_patch` on `data/`, `bash` `git push` -> denied; `apply_patch` adding untracked `tests/test_scenarios.py` and `view` on `tests/test_fitter.py` -> allowed).
- Live Copilot probe: editing `tests/test_fitter.py` was blocked before approval with `Denied by preToolUse hook: Blocked by repository hook: 'tests/test_fitter.py' is a committed test...`.

## Real Benchmark File Probes (Post-M2)
- Sandbox (`Copilot CLI 1.0.129`, `bwrap`): `!cat benchmark/ground_truth/case_01.json` -> `No such file or directory` (blocked).
- Sandbox control: `!head -c 100 benchmark/inputs/case_01.json` -> allowed (returned `"case_id": "case_01"` and ascending `x`).
- Hook (`echo` probes): `apply_patch` on committed `tests/test_scenarios.py` -> denied; `view` on `benchmark/ground_truth/case_01.json` -> denied; `view` on `benchmark/inputs/case_01.json` -> allowed.
- Git ignore (`git check-ignore -v`): `.gitignore:6` ignores `benchmark/ground_truth/`; `.gitignore:7` ignores `runs/`.
