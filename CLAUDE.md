@~/.claude/CLAUDE.md

# tg-dev-digest

A daily batch job that collects development articles from Hatena Bookmark, Zenn and GitHub Trending, has Gemini pick them, and sends them to Telegram. It runs on GitHub Actions alone and has no server.

The phase is **MVP**. The advisor may implement directly in open chat. Move up to the Issue-driven phase once the guarantee list (`docs/guarantees.md`) is in formal operation.

## Commands

```bash
python -m tg_dev_digest --dry-run                    # fetch real data, print to stdout without sending; seen is not written either
python -m tg_dev_digest --dry-run --sources trending # only some sources from digest.toml
python -m unittest discover -s tests                 # tests
```

`worker/` is a Cloudflare Worker (JS, no dependencies) that only calls `workflow_dispatch` on schedule. The user deploys it and runs `wrangler secret`.

The only dependency is Python 3.11 or later with its standard library (it uses `tomllib`). No build and no pip install.

## Concepts and boundaries

### Source and Item

A **source** is one `[[source]]` in `digest.toml`. `type` says how to read it (feed / zenn / trending), `name` is the identifier, and `label` is the name shown in Telegram. Even with the same `type = "feed"`, Hatena Bookmark and Qiita are separate sources.

An **Item** is one entry fetched from a source. Identity is decided by `Item.key` (the normalized URL), not by title, because each source writes titles differently and the model rewrites them too.

### Filtered and unfiltered sources

Sources with `filter = true` are expected to include off-topic articles (Hatena Bookmark, Zenn). Their new items are passed to Gemini together, and the selected ones are sent as one message (`[filter].header`).

Sources with `filter = false` are worth browsing without narrowing the field (GitHub Trending). They are not passed to Gemini, and each source is sent as a separate message.

Decide this per source; do not apply it uniformly to the whole run.

### Three routes into seen

seen is the list of "URLs that no longer need to be sent", not the list of "URLs that were sent". A URL gets in by one of three routes.

| Route | When | Why it is added |
|---|---|---|
| `alive` | A URL in seen was still listed on a feed | Move it to the newest end so it is not pushed out while it stays listed |
| Sent | It passed filtering and was sent | Never send it again |
| Filtered out | Gemini did not pick it | Do not have it judged again the next day (saves tokens) |

These are not added:

- New items over the limit, which this run did not handle. They remain candidates for the following days
- Articles of a `Section` that failed to send. They are resent on the next run
- Everything in a `--dry-run` run

### Section

One message's worth of content sent to Telegram (split if long). One `Section` collects the filtered sources, and each unfiltered source gets its own. `evaluated` is the set of URLs added to seen when the send succeeds, and includes the filtered-out ones.

## How it runs

### How a run is started

The Cron Trigger in `worker/` starts the run on time via `workflow_dispatch`. The schedule in `digest.yml` is a fallback: `Load state` looks at the last commit of the `state` branch and skips the following steps if it is within 20 hours. This check applies only to schedule, not to manual dispatches or dispatches from the Worker.

### Flow of one run

1. `config.load` reads `digest.toml` and, if `DIGEST_SOURCES` is set, narrows to those sources only
2. `digest.collect` fetches per source and splits each feed into three
   - URL in seen → `alive` (only moved to the newest end)
   - Not in seen, within the limit → new items for this run
   - Not in seen, over the limit → left untouched (stays a candidate for the following days)
3. New items of `filter = true` sources are gathered into one `Section`, and `select.select` has Gemini choose numbers. Every other source becomes its own `Section`
4. Each `Section` is split by `telegram.render` into 4000 chars or fewer and sent. The `evaluated` of each successfully sent `Section` (including filtered-out ones) is added to seen
5. `seen.txt` is truncated to the latest `[seen].max` entries and saved

### state branch

`seen.txt` lives on the `state` branch, not main. `digest.yml` extracts it with `git show` before the run, and afterwards creates a single parentless commit with `hash-object` → `mktree` → `commit-tree` and force-pushes it. No history remains and main stays clean.

Nothing is saved with `--dry-run` or the `dry_run` input.

## Conventions

### Standard library only

No dependency packages. HTTP is `urllib`, HTML is `html.parser`, XML is `xml.etree`, config is `tomllib`. Keep it runnable with just `python -m tg_dev_digest`, both on Actions and locally.

When you want to add one, first check whether a few dozen lines of standard library would do.

### External I/O comes in as arguments

`digest.run` receives `fetch` / `complete` / `send` as functions. `select.gemini_complete` and `telegram.sender` are factories that take `http.post_json` and return a function. Only `__main__.py` assembles the real ones.

Tests only need to pass in fake functions. No mock library.

### Add sources by type

A site with a feed needs only `type = "feed"` and a URL setting, with no code. Write code only when there is no feed, or the feed lacks the ordering you want (ranking): add one `parse(body, source, label) -> list[Item]` in `sources/` and a branch in `build` in `sources/__init__.py`.

Unknown keys in a `[[source]]` of `digest.toml` go into `SourceConfig.options`. Read source-specific settings (such as `language` of `trending`) from there.

### Contain failures per source

One source failing to fetch, filtering failing, or one message failing to send must not stop the whole run. Report failures through `log`, count them, and return exit code 1 at the end. If filtering fails, add 「未選別」 to the heading and send everything as is.

### Strings

- Logs are in English; headings shown in Telegram are in Japanese
- Telegram messages are sent in HTML mode, so always pass titles, descriptions and URLs through `html.escape`
- Comments are written in English, only where the reason for doing something is not obvious

## 検証手段

`python -m unittest discover -s tests` must always pass before a PR. CI (`.github/workflows/ci.yml`) runs the same command.

After changing source parsing, fetch real data once with `python -m tg_dev_digest --dry-run` and visually check the counts and the message shape. Without `GEMINI_API_KEY`, filtering is skipped and the output carries the 「未選別」 heading.

## Guarantees

What the following promise is written as `# Guarantee: <one English sentence>` right before the test that holds it: the arguments and exit codes of `python -m tg_dev_digest`, what one run sends and remembers, how `digest.toml` and environment variables are interpreted, the shape of the messages that arrive on Telegram, and the feed formats that `type = "feed"` can read. Helper functions such as parsing the filtering model's response or the per-source HTML and API parsing, `worker/`, `.github/workflows/`, visual checks on real data and development checks are not guarantees.

- Before adding, changing or removing a guarantee, put the English sentence and its Japanese translation in the issue's 保証 section and get the user's approval
- After editing the comments, regenerate `docs/guarantees.md` with `python3 .claude/scripts/guarantees.py list --write`. Do not edit it by hand
- Before committing, run `python3 .claude/scripts/guarantees.py changed` and ask the user about any existing guarantee it reports that was not approved

## 検証手順の雛形

Hand the user any check that cannot be completed on the Agent side.

- Manually run `digest` on Actions with `dry_run` and check the filtering results and messages in the log
- Production delivery: the message arrives on Telegram, and `seen.txt` on the `state` branch is updated

## Cautions when making changes

- **Do not let the model return titles.** Have it return numbers only, and take title, URL and source from our own `Item`. Returned titles break matching and the JSON
- **Add to seen only what was sent successfully.** A failed item that gets added never arrives
- Source, limit and filtering settings go in `digest.toml`. Do not add structured settings to environment variables (only secrets and the `DIGEST_SOURCES` narrowing)
