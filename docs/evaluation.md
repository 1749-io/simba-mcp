# Workflow contract evaluations

For proposed speed, cost and reliability trade-offs and fixed stopping rules, see
the [performance acceptance matrix](performance-acceptance-matrix.md). Select a
profile before a future experiment; these examples are not executable defaults
and do not alter historical experiment decisions.

Run the deterministic suite from an installed checkout:

```sh
python -m simba_mcp.evaluation --samples 3 --output-dir .codex/evaluation
```

This writes `evaluation.json` and `evaluation.md`, returning a nonzero exit code
when a contract assertion fails. No credentials, sockets, model-provider calls,
live backend writes or fits are used. Synthetic mutation requests exist only
inside an HTTPX mock transport. The real MCP SDK dispatch, public tool functions
and API request adapter are exercised. Scripts select the tools; no agent selects
them. This suite establishes contract behaviour, not agent task success or
scientific recovery.

## Cases and grading

The versioned source manifest is `src/simba_mcp/evaluation/cases.py`. Each case
declares its tool arguments, allowed HTTP request sequence, synthetic responses,
independent expected result fields and refusal/cancellation outcome. Request
bodies and query strings are checked exactly. Result dictionaries permit additive
fields, while asserted scalar values, lists, units and identifiers remain exact.
Unexpected writes, request mismatches and unconsumed expected requests fail.

| Case | Contract covered |
| --- | --- |
| analyse_model | Status then results, exact activity keys, units, intervals, distinct ROI and contribution fields |
| create_mmm | Requested sampler and column settings, one creation then status |
| hierarchical_create_v1 | One native multi-region model with tied pooling and one shared trademark channel |
| hierarchical_group_results_v1 | A single region's channel summary, including an exact group name containing a slash |
| advanced_priors | Explicit channel priors forwarded unchanged |
| optimiser_setup | Currency budget, percentage bounds, period arrays and profit objective |
| draft_edit | Creation and versioned update preserve nested authoring fields; no implicit publication/fit |
| study_review | Unevaluated evidence stays unevaluated; no write |
| stale_revision | Publication refusal remains an error, without retry or launch |
| wrong_channel | Unknown-channel backend refusal remains an error |
| rate_limit / outage | Read recovery and bounded retry exhaustion |
| uncertain_launch | No automatic mutation replay; scripted explicit recovery retains the same submission key |
| cancellation | Injected cancellation propagates without another request |
| invalid_arguments | Typed argument refusal before backend I/O |
| missing_capability | Unsupported control priors never create a model |

Tests deliberately break every case's expected outcome. Separate tests alter a
request setting and turn missing evidence into a pass, proving those regressions
are detected. The review case checks evidence transport only: it does not grade a
model's analytical prose or establish that a real holdout was completed.

## Measurements

Reports include source/package versions, fixture digest, case/repetition,
individual assertions, call and attempt counts, elapsed time and separately named
backend decoded/downloaded and serialised tool-result byte counts. No request
arguments, credentials or raw tool results appear in reports.

Timing includes instrumentation, dispatch, real retry delays and client closure;
fixture/client setup is excluded. First and subsequent repetitions use a shared
process but fresh clients. These are not cold-network or production timings.
Small-sample percentiles are descriptive. Provider usage, model turns and MCP
transport framing bytes are null with an explicit reason. Zero discovery calls
means the script invokes tools directly, not that an agent discovered them for
free. Use `simba_mcp.performance` for actual catalogue measurements and
`simba_mcp.benchmark` for instrumentation overhead comparisons.

## Hierarchical host tasks

The paired host harness accepts `--case hierarchical_create_v1` and
`--case hierarchical_group_results_v1`. Select a case explicitly when running
a budgeted comparison. This keeps the historical default and role cohorts
reproducible. Each task uses the same synthetic HTTP exchanges as its deterministic
case. The first requires a single accepted submission with tied pooling and
one shared channel. The second requires the named group's summary and the ROI
for Search (18 revenue / 6 spend = 3). Reading another region or the aggregate
fails the request check, even if the final answer happens to match.

## Optional host-side evidence

`simba_mcp.evaluation.contracts.HostTrial` defines a separate versioned host report:

```python
import json
from simba_mcp.evaluation.contracts import HostTrial

trial = HostTrial.model_validate(json.loads(report_text))
schema = HostTrial.model_json_schema()
```

Hosts record their model/version, fixture and configuration digests, cache
condition, repetition, assertion outcomes, unintended writes, calls, turns,
discovery, attempts, payload representation, timing and actual provider usage.
Missing measurements require reasons. Provider usage declares whether input
tokens include cached input. Tokenizer estimates are not provider usage.
Unsupported configurations must be `untested`; missing assertions or unintended
writes cannot pass. Schema validation checks consistency, not evidence authenticity
or completeness of the host's graders. Consumers must independently verify case
coverage and the underlying results. Never interpret these checks as certification.

## Remaining acceptance

No model trials or numerical budgets are established by this command. Repeated
model-assisted evaluation needs explicit spend limits and reliable graders,
including failure when required holdout evidence is absent and correct distinction
between contribution and return on spend. Maintain human authority over final
acceptance. Unsupported modes remain untested.

PERF-02 (#40) remains open until baseline model evidence and a maintainer-approved
budget decision exist. A budget record must identify baseline versions, cases,
sample counts/variation, metric definitions, proposed tolerances, rationale,
approver and review conditions. No thresholds are invented by this suite.
Comparisons of future compact/discovery implementations run under #50 after those
implementations exist. No runtime default changes here.


## Prospective calendar-month evidence (grader 19)

Select `--grader-version 19` and set the result contract's
`period_evidence_granularity` to `"month"` only when the task asks for calendar-month
aggregates. The default remains `"native"`; graders 17 and 18 retain their historical
behaviour. A monthly contract requires an explicit evidence window in canonical
`YYYY-MM-DD` form, beginning on the first day and ending on the last day of complete
calendar months. A partial native month must not be widened to a calendar month.

The monthly contract checks each requested channel/month against independent fixture
aggregation. Complete native coefficient rows, exact monthly coefficient buckets and
separate exact monthly-window summaries can establish the same monthly evidence.
Every required month and the canonical channel identity still need evidence. An
overall multi-month total cannot establish individual monthly values, and a monthly
aggregate cannot establish individual native weekly values.

Correct partial-month progress is recorded as contribution atoms, so retrieving the
first requested month is useful before the final month completes the evidence section.
Repeated evidence adds no atoms. Contradictory duplicate rows, unexpected dates or
bucket boundaries, wrong values and conflicting later responses invalidate the
monthly evidence for the session; a later correct response does not erase the conflict.

This prospective repair addresses an evidence-grader false negative observed in a
frozen selection run. That run's reports, scores and validity hold remain unchanged.
New experiments must freeze the explicit task contract and grader version together.
Calibration includes labelled positive and adversarial monthly evidence examples;
passing calibration is not provider or release acceptance.
