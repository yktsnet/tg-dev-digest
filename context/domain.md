# Concepts and boundaries

## Source and Item

A **source** is one `[[source]]` in `digest.toml`. `type` is how to read it (feed / zenn / trending), `name` is the identifier, and `label` is the name shown in Telegram. Even with the same `type = "feed"`, Hatena Bookmark and Qiita are separate sources.

An **Item** is one entry obtained from a source. Identity is decided by `Item.key` (the normalized URL), not by title, because titles are written differently per source and the model also rewrites them.

## Filtered and unfiltered sources

Sources with `filter = true` are expected to include off-topic articles (Hatena Bookmark, Zenn). Their new items are passed to Gemini together, and the selected ones are sent as one message (`[filter].header`).

Sources with `filter = false` are worth browsing without narrowing the field (GitHub Trending). They are not passed to Gemini, and each source is sent as a separate message.

Decide this per source; do not apply it uniformly to the whole run.

## Three routes into seen

seen is the list of "URLs that no longer need to be sent", not the list of "URLs that were sent". There are three routes in.

| Route | When | Why it is added |
|---|---|---|
| `alive` | A URL in seen was still listed on a feed | Move it to the newest end so it is not pushed out while it stays listed |
| Sent | It passed filtering and was sent | Never send it again |
| Filtered out | Gemini did not pick it | Do not have it judged again the next day (saves tokens) |

What is not added is also decided.

- New items over the limit, not handled this time. They remain candidates for the following days
- Articles of a `Section` that failed to send. They are resent on the next run
- Everything in a `--dry-run` run

## Section

One message's worth of content sent to Telegram (split if long). There is one gathering the filtered sources, and one for each unfiltered source. `evaluated` is the set of URLs added to seen when the send succeeds, and includes the filtered-out ones.
