# Conventions

## Standard library only

No dependency packages. HTTP is `urllib`, HTML is `html.parser`, XML is `xml.etree`, config is `tomllib`. Keep it runnable with just `python -m tg_dev_digest`, both on Actions and locally.

When you want to add one, first check whether a few dozen lines of standard library would do.

## External I/O comes in as arguments

`digest.run` receives `fetch` / `complete` / `send` as functions. `select.gemini_complete` and `telegram.sender` are factories that take `http.post_json` and return a function. Only `__main__.py` assembles the real ones.

Tests run just by passing fake functions. No mock library.

## Add sources by type

A site with a feed is added with only `type = "feed"` and a URL setting, without writing code. Write code only when there is no feed, or the desired ordering (ranking) is not in the feed: add one `parse(body, source, label) -> list[Item]` in `sources/` and a branch in `build` in `sources/__init__.py`.

Unknown keys in a `[[source]]` of `digest.toml` go into `SourceConfig.options`. Read source-specific settings (such as `language` of `trending`) from there.

## Contain failures per source

One source failing to fetch, filtering failing, or one message failing to send must not stop the whole run. Report failures through `log`, count them, and return exit code 1 at the end. On a day filtering fails, add 「未選別」 to the heading and send as is.

## Strings

- Logs are in English; headings shown in Telegram are in Japanese
- Telegram messages are sent in HTML mode, so always pass titles, descriptions and URLs through `html.escape`
- Comments are written in English, only where the reason for doing something is not obvious
