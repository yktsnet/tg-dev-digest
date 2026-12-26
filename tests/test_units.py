import contextlib
import io
import os
import tempfile
import tomllib
import unittest

from tg_dev_digest import __main__, config, select, sources, telegram
from tg_dev_digest.item import Item, normalize_url
from tg_dev_digest.sources import feed


class NormalizeUrlTest(unittest.TestCase):
    # Guarantee: URLs that differ only in scheme, host letter case, trailing slash, fragment or utm_ parameters are treated as the same article.
    def test_collapses_variants(self):
        base = normalize_url("https://example.com/a")
        for v in [
            "http://example.com/a",
            "https://EXAMPLE.com/a/",
            "https://example.com/a#top",
            "https://example.com/a?utm_source=x&utm_medium=y",
        ]:
            self.assertEqual(normalize_url(v), base, v)

    # Guarantee: URLs that differ in a meaningful query are treated as different articles.
    def test_keeps_meaningful_query(self):
        self.assertNotEqual(normalize_url("https://e.com/?p=1"), normalize_url("https://e.com/?p=2"))


class FeedTest(unittest.TestCase):
    # Guarantee: With type = "feed", the title, link and category are read from each item of an RSS 2.0 feed.
    def test_rss2(self):
        xml = b"<rss><channel><item><title>T</title><link>https://e.com/1</link><category>c</category></item></channel></rss>"
        [it] = feed.parse(xml, "s", "S")
        self.assertEqual((it.title, it.url, it.tags), ("T", "https://e.com/1", ["c"]))

    # Guarantee: With type = "feed", the title, the rel="alternate" link and the term of category are read from each entry of an Atom feed.
    def test_atom(self):
        xml = (
            b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>T</title>'
            b'<link rel="alternate" href="https://e.com/1"/><category term="c"/></entry></feed>'
        )
        [it] = feed.parse(xml, "s", "S")
        self.assertEqual((it.title, it.url, it.tags), ("T", "https://e.com/1", ["c"]))


    # Guarantee: With type = "feed", the title and link are read from each item of an RSS 1.0 feed.
    def test_rss1(self):
        xml = (
            b'<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" xmlns="http://purl.org/rss/1.0/">'
            b"<item><title>T</title><link>https://e.com/1</link></item></rdf:RDF>"
        )
        [it] = feed.parse(xml, "s", "S")
        self.assertEqual((it.title, it.url), ("T", "https://e.com/1"))


class SelectTest(unittest.TestCase):
    def test_parse_ids_ignores_out_of_range_and_duplicates(self):
        self.assertEqual(select.parse_ids('ok {"ids":[2, 2, 9, 0, "1"]}', 3), [0, 1])

    def test_parse_ids_rejects_missing_list(self):
        with self.assertRaises(ValueError):
            select.parse_ids('{"items":[]}', 3)


class TelegramTest(unittest.TestCase):
    # Guarantee: Each message returned by telegram.render is at most telegram.LIMIT (4000 characters).
    # Guarantee: telegram.render splits articles that do not fit in one message into multiple messages.
    # Guarantee: telegram.render HTML-escapes titles.
    def test_escapes_and_splits(self):
        items = [Item("s", "L", "<b>&" + str(i), f"https://e.com/{i}") for i in range(200)]
        msgs = telegram.render("H", items)
        self.assertGreater(len(msgs), 1)
        self.assertTrue(all(len(m) <= telegram.LIMIT for m in msgs))
        self.assertIn("&lt;b&gt;&amp;0", msgs[0])


class ConfigTest(unittest.TestCase):
    def write(self, text):
        d = tempfile.mkdtemp()
        path = os.path.join(d, "digest.toml")
        with open(path, "w") as f:
            f.write(text)
        return path

    def test_repo_config_loads(self):
        cfg = config.load({"DIGEST_CONFIG": "digest.toml"})
        self.assertEqual([s.name for s in cfg.sources], ["hatena", "zenn", "trending"])
        self.assertEqual(cfg.seen_max, 200)
        self.assertEqual([s.name for s in cfg.sources if s.filter], ["hatena", "zenn"])

    # Guarantee: When DIGEST_SOURCES is passed, only those sources in digest.toml are targeted.
    # Guarantee: An environment variable that is only whitespace is treated as unset.
    def test_env_selects_sources_and_empty_vars_are_ignored(self):
        path = self.write(TOML)
        cfg = config.load({"DIGEST_CONFIG": path, "DIGEST_SOURCES": "trending", "GEMINI_API_KEY": ""})
        self.assertEqual([s.name for s in cfg.sources], ["trending"])
        cfg = config.load({"DIGEST_CONFIG": path, "DIGEST_SOURCES": " "})
        self.assertEqual([s.name for s in cfg.sources], ["zenn", "trending"])

    # Guarantee: Naming a disabled or unknown source in DIGEST_SOURCES raises ValueError.
    def test_disabled_and_unknown_sources(self):
        path = self.write(TOML)
        with self.assertRaises(ValueError):
            config.load({"DIGEST_CONFIG": path, "DIGEST_SOURCES": "qiita"})

    # Guarantee: A source with enabled = false is not targeted.
    def test_disabled_source_is_not_loaded(self):
        cfg = config.load({"DIGEST_CONFIG": self.write(TOML)})
        self.assertNotIn("qiita", [s.name for s in cfg.sources])

    # Guarantee: Unknown keys in [[source]] go into SourceConfig.options.
    # Guarantee: Writing language on a source with type = "trending" in digest.toml makes the fetch URL https://github.com/trending/<language>.
    def test_extra_keys_become_options(self):
        cfg = config.parse(tomllib.loads(TOML))
        trending = cfg.sources[1]
        self.assertEqual(trending.options, {"language": "python"})
        self.assertEqual(sources.build(trending).url, "https://github.com/trending/python")


class CliTest(unittest.TestCase):
    def setUp(self):
        d = tempfile.mkdtemp()
        self.path = os.path.join(d, "digest.toml")
        with open(self.path, "w") as f:
            f.write(TOML)
        self.env = {"DIGEST_CONFIG": self.path, "DIGEST_STATE": os.path.join(d, "seen.txt")}

    def main(self, argv, env):
        calls = {}

        def fake_run(cfg, **kw):
            calls["cfg"] = cfg
            return 0

        orig_load, orig_run = __main__.config.load, __main__.digest.run
        __main__.config.load = lambda: orig_load(env)
        __main__.digest.run = fake_run
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                code = __main__.main(argv)
        finally:
            __main__.config.load, __main__.digest.run = orig_load, orig_run
        return code, calls

    # Guarantee: When --sources is passed to python -m tg_dev_digest, only those sources in digest.toml are targeted.
    def test_sources_flag_selects_sources(self):
        code, calls = self.main(["--dry-run", "--sources", "trending"], self.env)
        self.assertEqual(code, 0)
        self.assertEqual([s.name for s in calls["cfg"].sources], ["trending"])

    # Guarantee: Without Telegram credentials and without --dry-run, python -m tg_dev_digest returns exit code 2 without running.
    def test_missing_telegram_credentials_exit_2_without_running(self):
        code, calls = self.main([], self.env)
        self.assertEqual(code, 2)
        self.assertNotIn("cfg", calls)


TOML = """
[[source]]
name = "zenn"
type = "zenn"
limit = 5
filter = true

[[source]]
name = "trending"
type = "trending"
language = "python"

[[source]]
name = "qiita"
url = "https://qiita.com/popular-items/feed"
enabled = false
"""


if __name__ == "__main__":
    unittest.main()
