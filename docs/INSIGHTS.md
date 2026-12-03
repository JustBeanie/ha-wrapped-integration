# Home insight catalogue

M2 generates Home Wrapped from long-term statistics and optional in-memory sources. Each fact
contains its source IDs, query period, observed coverage, value and unit. Unavailable insights
appear under `skipped` with a reason; missing data never becomes a fabricated zero or an estimate
of a whole year. Personal insights arrive in M4.

| Insight ID | Calculation | Sources | Limits |
| --- | --- | --- | --- |
| `energy_totals` | Differences in HA's normalised cumulative sum, in kWh; grid import/export and solar use configured meter groups | S1, S6 when configured | Without Energy preferences, each energy meter gets its own labelled fact; meters are never added together into a guessed household total |
| `self_sufficiency` | `100 × (consumption − grid import) / consumption`, where consumption is import + solar + battery discharge − export − battery charge | S1, S6 | Requires complete configured flows, positive consumption and matching observed windows on every input; reports energy covered without grid imports during this period, without tracing the original source of stored charge |
| `top_consumer` | Highest recorded kWh among configured individual-device meters; includes the top five | S1, S6 | Wh/kWh/MWh are normalised; unconfigured devices are not guessed |
| `temperature_extremes` | Highest maximum and lowest minimum, with sensor names and local dates | S1 | C/F/K converted to °C for comparison; recorded extrema, not daily average temperatures |
| `humidity_range` | Lowest minimum and highest maximum from humidity statistics | S1 | A percent-valued sensor needs humidity classification |
| `co2_peak` | Highest maximum from CO₂ statistics | S1 | A ppm sensor needs CO₂ classification; no health inference |
| `devices_added` | Retained device entries created in the period | S5 | Ignore placeholder dates in 1970; entity creation churn is not counted; deleted devices may be missing |
| `integrations_added` | Retained config entries created in the period, excluding HA Wrapped | S5 | Deleted entries may be missing |
| `batteries_replaced` | Consecutive hourly battery means rising by at least 40 percentage points | S1 | Labelled possible replacements; charging can qualify, and rises across gaps are not counted |
| `backups_taken` | Retained backups dated inside the period | S8 | Inventory only; expired backups and unavailable agents can make it incomplete |

## Coverage and reproducibility

Year boundaries follow the home's time zone. Statistics use half-open windows and an extra
preceding hour for the consumption baseline. A single cumulative reading cannot prove any
consumption. The recorder helper handles meter resets through its normalised `sum` column.
Removed entities remain eligible through their statistic IDs.

Statistics coverage is the number of observed hourly records divided by hours in the requested
period, including gaps. A composite uses the weakest input's coverage; its date bounds enclose
all inputs so disjoint sensor histories never produce an inverted range. Retained inventories
cannot establish historical completeness, so their coverage fraction is `null` with an explicit
inventory limitation; ranking treats this as uncertain evidence.

Energy facts also include measured monthly totals for the M3 bar chart and exact-value table.
The ranker scores magnitude and coverage, penalises repeated categories and subjects, and pins an
available energy total. Ties use a stable hash seeded by period and scope. It selects at most
14 insight cards; fewer available facts produce a shorter story. No facts produces a clear empty
state. The story has an intro, ranked insights, a supported archetype when available, a summary
and an outro. M2 supports Gadget Collector when at least five retained devices were added.

Every completed recap version is saved with Home Assistant `Store` before readiness is published.
Files are separated by config entry and year, loaded on demand, included in normal HA backups,
and removed when the integration entry is deleted. Regeneration keeps older versions.

## Synthetic recorder fixtures

Run these from the repo root in the same Python environment as the test suite:

```sh
python -m tools.fixtures.generate /tmp/wrapped-small.db --size small --seed 42
python -m tools.fixtures.generate /tmp/wrapped-medium.db --size medium --seed 42
python -m tools.fixtures.generate /tmp/wrapped-large.db --size large --seed 42
```

The generator creates real recorder schema-53 SQLite tables, hourly statistics, a baseline row,
and a JSON manifest. It refuses to overwrite an existing file. Small, medium and large profiles
have 12, 100 and 1,000 statistic IDs. The default 365-day large fixture contains about 8.76 million
rows; use `--days` for a smaller sample. Inserts are bounded to 1,000 rows per batch.

Tests read these tables through HA's actual recorder helpers. Golden stories in `tests/golden/`
cover a full-year small fixture and partial medium/large fixtures (14 and 2 days). Independent
assertions check arithmetic, mixed units, missing sources, coverage and privacy. To deliberately
refresh snapshots after reviewing a behavior change:

```sh
UPDATE_GOLDENS=1 python -m pytest tests/test_engine.py -q
```

The fixture generator adapts table metadata to the minimum and newest supported HA harnesses.
The CI matrix must pass before adding a recorder schema version to the supported list.
