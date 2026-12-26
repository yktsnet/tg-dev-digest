# Structure

```
tg_dev_digest/
├── __main__.py      # CLI. Reads config, assembles the real http / Gemini / Telegram and passes them to digest.run
├── config.py        # loads digest.toml and environment variables
├── digest.py        # fetch → dedupe → filter → send → update seen
├── item.py          # Item and URL normalization
├── seen.py          # seen.txt (the latest N URLs)
├── select.py        # prompt for the filtering model and parsing of the numbers
├── telegram.py      # message building and splitting, sendMessage
├── http.py          # urllib GET / POST JSON
└── sources/
    ├── __init__.py  # picks the fetch target and parser from the SourceConfig type
    ├── feed.py      # RSS 1.0 / 2.0 / Atom
    ├── zenn.py      # Zenn API (daily ranking)
    └── trending.py  # GitHub Trending HTML
tests/
├── test_digest.py   # runs digest.run with fake fetch / complete / send
└── test_units.py    # normalization, feed parsing, number parsing, splitting, config
digest.toml          # source, limit and filtering settings
.github/workflows/
├── digest.yml       # daily run. Also reads and writes the state branch
└── ci.yml           # tests
worker/
├── wrangler.jsonc   # Cron Trigger and dispatch target
└── src/index.js     # only POSTs workflow_dispatch on scheduled
```

## How a run is started

The Cron Trigger in `worker/` starts the run on time via `workflow_dispatch`. The schedule in `digest.yml` is a fallback: `Load state` looks at the last commit of the `state` branch and skips the following steps if it is within 20 hours. This check applies only to schedule, not to manual dispatches or dispatches from the Worker.

## Flow of one run

1. `config.load` reads `digest.toml` and, if `DIGEST_SOURCES` is set, narrows to those sources only
2. `digest.collect` fetches per source and splits each feed into three
   - URL in seen → `alive` (only moved to the newest end)
   - Not in seen, within the limit → new items for this run
   - Not in seen, over the limit → left untouched (stays a candidate for the following days)
3. New items of `filter = true` sources are gathered into one `Section`, and `select.select` has Gemini choose numbers. Every other source becomes its own `Section`
4. Each `Section` is split by `telegram.render` into 4000 chars or fewer and sent. The `evaluated` of each successfully sent `Section` (including filtered-out ones) is added to seen
5. `seen.txt` is truncated to the latest `[seen].max` entries and saved

## state branch

`seen.txt` lives on the `state` branch, not main. `digest.yml` extracts it with `git show` before the run, and afterwards creates a single parentless commit with `hash-object` → `mktree` → `commit-tree` and force-pushes it. No history remains and main stays clean.

Nothing is saved with `--dry-run` or the `dry_run` input.
