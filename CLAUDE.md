@~/.claude/CLAUDE.md
@context/conventions.md
@context/structure.md
@context/domain.md

# tg-dev-digest

A daily batch that collects development articles from Hatena Bookmark, Zenn and GitHub Trending, has Gemini pick them, and sends them to Telegram. It runs on GitHub Actions alone and has no server.

The phase is **MVP**. The advisor may implement directly in open chat. Move up to the Issue-driven phase once the guarantee list (`docs/guarantees.md`) is in formal operation.

## Commands

```bash
python -m tg_dev_digest --dry-run                    # fetch real data, print to stdout without sending; seen is not written either
python -m tg_dev_digest --dry-run --sources trending # only some of digest.toml
python -m unittest discover -s tests                 # tests
```

`worker/` is a Cloudflare Worker (JS, no dependencies) that only calls `workflow_dispatch` on schedule. The user does the deploy and `wrangler secret`.

The only dependency is the standard library of Python 3.11 or later (uses `tomllib`). No build and no pip install.

## 検証手段

Always pass `python -m unittest discover -s tests` before a PR. CI (`.github/workflows/ci.yml`) runs the same command.

After touching source parsing, fetch real data once with `python -m tg_dev_digest --dry-run` and visually check the counts and the message shape. Without `GEMINI_API_KEY`, filtering is skipped and the output carries the 「未選別」 heading.

## Guarantees

What the following promise is written as `# Guarantee: <one English sentence>` right before the test that holds it: the arguments and exit codes of `python -m tg_dev_digest`, what one run sends and remembers, how `digest.toml` and environment variables are interpreted, the shape of the messages that arrive on Telegram, and the feed formats that `type = "feed"` can read. Helper functions such as parsing the filtering model's response or the per-source HTML and API parsing, `worker/`, `.github/workflows/`, visual checks on real data and development checks are not guarantees.

- Before adding, changing or removing a guarantee, put the English sentence and its Japanese translation in the issue's 保証 section and get the user's approval
- After editing the comments, regenerate `docs/guarantees.md` with `python3 .claude/scripts/guarantees.py list --write`. Do not edit it by hand
- Before committing, run `python3 .claude/scripts/guarantees.py changed` and ask the user about any existing guarantee it reports that was not approved

## 検証手順の雛形

Hand checks that cannot be completed on the Agent side to the user.

- Manually run `digest` on Actions with `dry_run` and check the filtering results and messages in the log
- Production delivery (arrives on Telegram), and `seen.txt` on the `state` branch is updated

## Cautions when making changes

- **Do not let the model return titles.** Have it return numbers only, and take title, URL and source from our own `Item`. Returning titles breaks matching and JSON
- **Put into seen only what was sent successfully.** Adding failed items means they never arrive
- External I/O (HTTP, LLM, Telegram) comes in through the arguments of `digest.run`. Do not import `http` from `digest.py`. Tests run by passing fakes
- Source, limit and filtering settings go in `digest.toml`. Do not add structured settings to environment variables (only secrets and the `DIGEST_SOURCES` narrowing)
