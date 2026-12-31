# Command Runner

**One job:** choose and run one of a skill's offered commands, and report the result.

| | |
| --- | --- |
| Single input | One task and a skill's commands (`input_contract: text`) |
| Single output | The command + its PASS result (`output_contract: label`) |
| Tools | `run_skill` — only the listed commands |
| The model's one choice | Which offered command (and choice) to run |
| Code does | Lists the commands (`prepare`); runs the picked one and checks it PASSed (mode check) |
| The agent answers | one letter, or a skip: `off-topic` or `unsure` |

## Diagnostic cases (`cases/`)

| Case | Expected |
| --- | --- |
| `normal` | `success` — a command runs and passes |
| `missing-input` | `nothing_found` — fewer than 2 commands |
| `command-fails` | `error` — the command ran but did not pass |
| `exit` | `nothing_found` — the agent skips |

Run them in Agent Diagnostics; the part must clear its reliability bar (all cases to their expected
status through `run_part`) before a squad uses it.
