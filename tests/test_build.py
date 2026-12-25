#!/usr/bin/env python3
"""Deterministic checks on the generated catalogue.

README.md is the source of truth; scripts/build.py parses it into
public/spells.js (the browser payload) and public/spells.json (the
machine-readable copy described by public/spells.schema.json).

Everything here is mechanical: rebuild from README in a scratch copy of the
repo and compare, then assert the invariants the site and the MCP server
rely on. No browser, no network.

    python3 -m unittest discover -s tests -v
"""

from __future__ import annotations

import html
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from scripts.build import (
    CAT_ORDER,
    FEATURE_BROWSERS,
    SUPPORT_AS_OF,
    astro_for,
    combine_support,
    derive_status,
    detect_features,
    guard_unknown_features,
    tailwind_for,
    highlight_css,
    highlight_html,
    inline_md_to_html,
    rewrite_preview_css,
)

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "public"
SPELLS_JSON = PUBLIC / "spells.json"
INDEX_HTML = PUBLIC / "classic" / "index.html"
LIGHT_INDEX_HTML = PUBLIC / "index.html"
SCHEMA_PATH = PUBLIC / "spells.schema.json"


def load_catalogue() -> dict:
    return json.loads(SPELLS_JSON.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- json schema

# public/spells.schema.json only uses a handful of draft 2020-12 keywords, so
# rather than pull in a dependency this validates exactly those. Anything it
# does not recognise is an error, not a silent skip — a schema that grows a new
# keyword must fail loudly here instead of quietly stopping being validated.
ANNOTATION_KEYWORDS = {"$schema", "$id", "title", "description"}
SUPPORTED_KEYWORDS = ANNOTATION_KEYWORDS | {
    "type", "required", "properties", "additionalProperties",
    "enum", "items", "$ref", "minimum", "$defs",
}

JSON_TYPES = {
    "object": dict,
    "array": list,
    "string": str,
    "integer": int,
    "number": (int, float),
    "boolean": bool,
    "null": type(None),
}


class SchemaError(AssertionError):
    pass


def validate(instance, schema: dict, defs: dict, path: str = "$") -> None:
    unknown = set(schema) - SUPPORTED_KEYWORDS
    if unknown:
        raise SchemaError(
            f"{path}: schema uses keywords this validator does not implement: "
            f"{sorted(unknown)} — extend tests/test_build.py rather than "
            f"leaving them unchecked"
        )

    if "$ref" in schema:
        ref = schema["$ref"]
        prefix = "#/$defs/"
        if not ref.startswith(prefix):
            raise SchemaError(f"{path}: only local #/$defs/ refs are supported, got {ref!r}")
        return validate(instance, defs[ref[len(prefix):]], defs, path)

    if "type" in schema:
        expected = schema["type"]
        py = JSON_TYPES[expected]
        # bool is a subclass of int in Python; JSON does not agree.
        if isinstance(instance, bool) and expected in {"integer", "number"}:
            raise SchemaError(f"{path}: expected {expected}, got boolean")
        if not isinstance(instance, py):
            raise SchemaError(f"{path}: expected {expected}, got {type(instance).__name__}")

    if "enum" in schema and instance not in schema["enum"]:
        raise SchemaError(f"{path}: {instance!r} is not one of {schema['enum']}")

    if "minimum" in schema and instance < schema["minimum"]:
        raise SchemaError(f"{path}: {instance} is below minimum {schema['minimum']}")

    if isinstance(instance, dict):
        for key in schema.get("required", []):
            if key not in instance:
                raise SchemaError(f"{path}: missing required property {key!r}")
        props = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            extra = set(instance) - set(props)
            if extra:
                raise SchemaError(f"{path}: unexpected properties {sorted(extra)}")
        for key, value in instance.items():
            if key in props:
                validate(value, props[key], defs, f"{path}.{key}")

    if isinstance(instance, list) and "items" in schema:
        for i, item in enumerate(instance):
            validate(item, schema["items"], defs, f"{path}[{i}]")


# ------------------------------------------------------------------- helpers

def strip_css_comments(css: str) -> str:
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def class_names(css: str) -> list[str]:
    return re.findall(r"(?<![:\w.-])\.([a-zA-Z][\w-]*)", strip_css_comments(css))


def markup_classes(html: str) -> set[str]:
    groups = re.findall(r"""class=["']([^"']*)["']""", html)
    return {c for group in groups for c in group.split()}


def is_explanatory_only(html: str) -> bool:
    """True for previews that are just a `.demo-note` telling the reader why
    the effect cannot be shown on screen (print stylesheets, cross-document
    view transitions). Those have no markup to exercise, by design."""
    stripped = re.sub(r"""<p class=["']demo-note["']>.*?</p>""", "", html, flags=re.S)
    return not re.search(r"<[a-zA-Z]", stripped)


class BuildOutputTest(unittest.TestCase):
    """The committed artefacts are exactly what README.md produces."""

    def test_rebuild_from_readme_reproduces_committed_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            sandbox = Path(tmp)
            shutil.copy2(ROOT / "README.md", sandbox / "README.md")
            shutil.copytree(ROOT / "scripts", sandbox / "scripts")
            if (ROOT / "data").exists():
                shutil.copytree(ROOT / "data", sandbox / "data")
            (sandbox / "public").mkdir()

            result = subprocess.run(
                [sys.executable, "scripts/build.py"],
                cwd=sandbox, capture_output=True, text=True,
            )
            self.assertEqual(
                result.returncode, 0,
                f"scripts/build.py failed:\n{result.stdout}\n{result.stderr}",
            )

            for name in ("spells.json", "index.html", "classic/index.html"):
                with self.subTest(artefact=name):
                    rebuilt = (sandbox / "public" / name).read_bytes()
                    committed = (PUBLIC / name).read_bytes()
                    self.assertEqual(
                        rebuilt, committed,
                        f"public/{name} is stale — README.md changed without "
                        f"re-running `python3 scripts/build.py`",
                    )

    def test_build_is_idempotent(self):
        """Two runs from the same README produce byte-identical output."""
        outputs = []
        for _ in range(2):
            with tempfile.TemporaryDirectory() as tmp:
                sandbox = Path(tmp)
                shutil.copy2(ROOT / "README.md", sandbox / "README.md")
                shutil.copytree(ROOT / "scripts", sandbox / "scripts")
                (sandbox / "public").mkdir()
                subprocess.run(
                    [sys.executable, "scripts/build.py"],
                    cwd=sandbox, capture_output=True, text=True, check=True,
                )
                outputs.append((sandbox / "public" / "spells.json").read_bytes())
        self.assertEqual(outputs[0], outputs[1], "build.py output is not deterministic")


class SchemaTest(unittest.TestCase):
    """public/spells.json satisfies its own published contract."""

    def setUp(self):
        self.doc = load_catalogue()
        self.schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))

    def test_catalogue_validates_against_schema(self):
        validate(self.doc, self.schema, self.schema.get("$defs", {}))

    def test_schema_reference_points_at_the_published_schema(self):
        self.assertEqual(
            self.doc.get("$schema"), self.schema["$id"],
            "spells.json $schema does not match the schema's own $id",
        )

    def test_total_matches_the_number_of_spells(self):
        self.assertEqual(self.doc["total"], len(self.doc["spells"]))

    def test_typescript_and_schema_have_bidirectional_field_parity(self):
        types = (ROOT / "schema" / "spells.d.ts").read_text(encoding="utf-8")

        def interface_fields(name):
            match = re.search(
                rf"export interface {name}\s*{{([\s\S]*?)^}}",
                types,
                re.M,
            )
            self.assertIsNotNone(match, f"missing TypeScript interface {name}")
            return set(re.findall(r"^\s{2}([A-Za-z]\w*)\??\s*:", match.group(1), re.M))

        spell_schema = self.schema["$defs"]["spell"]
        self.assertEqual(
            interface_fields("Spell"),
            set(spell_schema["required"]),
            "Spell fields differ between JSON Schema and TypeScript",
        )
        self.assertEqual(
            interface_fields("BrowserSupport"),
            set(spell_schema["properties"]["browsers"]["properties"]),
            "BrowserSupport fields differ between JSON Schema and TypeScript",
        )

    def test_typescript_and_schema_have_enum_parity(self):
        types = (ROOT / "schema" / "spells.d.ts").read_text(encoding="utf-8")

        def union_values(name):
            match = re.search(rf"export type {name}\s*=([\s\S]*?);", types)
            self.assertIsNotNone(match, f"missing TypeScript union {name}")
            return set(re.findall(r'"([^"]+)"', match.group(1)))

        spell = self.schema["$defs"]["spell"]["properties"]
        self.assertEqual(union_values("Status"), set(spell["status"]["enum"]))
        self.assertEqual(union_values("StatusLabel"), set(spell["statusLabel"]["enum"]))
        self.assertEqual(union_values("JsNeed"), set(spell["jsNeed"]["enum"]))
        self.assertEqual(union_values("JsLabel"), set(spell["jsLabel"]["enum"]))
        self.assertEqual(
            union_values("PreviewActionKind"),
            set(self.schema["$defs"]["previewAction"]["properties"]["kind"]["enum"]),
        )


class SpellInvariantTest(unittest.TestCase):
    """Guarantees every consumer (site, MCP server, agents) keys off."""

    def setUp(self):
        self.spells = load_catalogue()["spells"]

    def test_ids_are_unique(self):
        dupes = [k for k, n in Counter(s["id"] for s in self.spells).items() if n > 1]
        self.assertEqual(dupes, [], f"duplicate spell ids: {dupes}")

    def test_numbers_are_unique(self):
        dupes = [k for k, n in Counter(s["number"] for s in self.spells).items() if n > 1]
        self.assertEqual(dupes, [], f"duplicate spell numbers: {dupes}")

    def test_id_is_derived_from_number(self):
        wrong = [s["id"] for s in self.spells if s["id"] != f"ds-{s['number']}"]
        self.assertEqual(wrong, [], f"ids out of sync with numbers: {wrong}")

    def test_identifying_fields_are_never_blank(self):
        # note/description/html are legitimately empty for some spells;
        # everything below is what the UI and the MCP server render directly.
        required = [
            "id", "number", "title", "section", "category", "rawCategory",
            "css", "previewHtml", "previewCss", "feature", "supportNote",
        ]
        blank = [
            f"{s['id']}.{field}"
            for s in self.spells for field in required
            if not str(s[field]).strip()
        ]
        self.assertEqual(blank, [], f"blank fields: {blank}")

    def test_status_label_agrees_with_status(self):
        wrong = [
            s["id"] for s in self.spells
            if s["status"] != s["statusLabel"].lower()
        ]
        self.assertEqual(wrong, [], f"status/statusLabel mismatch: {wrong}")

    def test_js_label_agrees_with_js_need(self):
        expected = {"none": "0 JS", "markup": "Markup"}
        wrong = [
            s["id"] for s in self.spells
            if expected[s["jsNeed"]] != s["jsLabel"]
        ]
        self.assertEqual(wrong, [], f"jsNeed/jsLabel mismatch: {wrong}")

    def test_progressive_status_matches_browser_support(self):
        """Every status is a deterministic projection of browser support."""
        for spell in self.spells:
            with self.subTest(spell=spell["id"]):
                levels = list(spell["browsers"].values())
                missing = levels.count("no")
                if missing >= 2:
                    expected = "progressive"
                elif missing == 1 or "partial" in levels:
                    expected = "newer"
                else:
                    expected = "baseline"
                self.assertEqual(
                    spell["status"],
                    expected,
                    f"{spell['id']} status disagrees with {spell['browsers']}",
                )

    def test_gap_fill_spells_have_honest_feature_and_support_contracts(self):
        by_id = {s["id"]: s for s in self.spells}
        self.assertEqual(by_id["ds-152"]["featureKeys"], ["has"])
        self.assertEqual(by_id["ds-152"]["status"], "baseline")
        self.assertEqual(by_id["ds-153"]["featureKeys"], ["calc-size"])
        self.assertEqual(by_id["ds-153"]["status"], "progressive")
        self.assertEqual(by_id["ds-154"]["featureKeys"], ["baseline"])
        self.assertEqual(by_id["ds-154"]["status"], "baseline")
        self.assertEqual(by_id["ds-155"]["featureKeys"], ["round-math", "property"])
        self.assertEqual(by_id["ds-155"]["status"], "baseline")
        for sid in ("ds-152", "ds-153", "ds-155"):
            self.assertIn("prefers-reduced-motion", by_id[sid]["css"])

    def test_categories_are_known_to_the_app(self):
        known = set(CAT_ORDER)
        used = {s["category"] for s in self.spells}
        unknown = sorted(used - known)
        self.assertEqual(
            unknown, [],
            f"categories missing from CAT_ORDER in scripts/build.py: {unknown}",
        )


class PreviewInvariantTest(unittest.TestCase):
    """The sandbox contract: previews are self-contained and shadow-DOM safe."""

    def setUp(self):
        self.spells = load_catalogue()["spells"]

    def test_preview_css_has_no_document_level_selectors(self):
        """rewrite_preview_css() maps :root/html/body onto the shadow :host.

        Anything left behind cannot match inside a shadow root, so the spell
        silently renders unstyled.
        """
        leaked = []
        for spell in self.spells:
            if spell.get("previewEnvironment") == "document":
                continue
            css = strip_css_comments(spell["previewCss"])
            if re.search(r"(?<![\w.#-])(:root\b|\bhtml\b|\bbody\b)(?![\w-])", css):
                leaked.append(spell["id"])
        self.assertEqual(leaked, [], f"previewCss still targets the document: {leaked}")

    def test_preview_rewriter_only_changes_selector_preludes(self):
        source = (
            '/* body :root html */\n'
            '.copy { content: "body :root html"; --label: body; }\n'
            'html > body .copy { color: red; }\n'
        )
        rewritten = rewrite_preview_css(source)
        self.assertIn('/* body :root html */', rewritten)
        self.assertIn('content: "body :root html"', rewritten)
        self.assertIn("--label: body", rewritten)
        self.assertIn(":host > .stage .copy", rewritten)
        self.assertNotIn(":host > :host", rewritten)

    def test_preview_rewriter_handles_nested_rule_lists(self):
        source = (
            "@media (width > 10px) { "
            "body > .card { color: red; } "
            ".card { content: 'body'; } }"
        )
        rewritten = rewrite_preview_css(source)
        self.assertIn(".stage > .card", rewritten)
        self.assertIn("content: 'body'", rewritten)

    def test_preview_html_has_no_remote_assets(self):
        """Previews must render offline — images are inlined as data: URIs."""
        offenders = []
        for spell in self.spells:
            for url in re.findall(r'(?:src|href)="([^"]+)"', spell["previewHtml"]):
                if url.startswith(("http://", "https://", "//")):
                    # target="_blank" demos deliberately link out; only assets
                    # (things the browser fetches to render) matter here.
                    continue
                if re.search(r"\.(jpg|jpeg|png|gif|webp|avif|svg)$", url, re.I):
                    offenders.append(f"{spell['id']} → {url}")
        self.assertEqual(offenders, [], f"previews reference local files that are not served: {offenders}")

    def test_preview_css_has_no_remote_assets(self):
        """Same rule for background images — a url('/hero-bg.jpg') 404s in the
        sandbox and the layer it paints comes out empty."""
        # Inline SVG data URIs contain url(%23gradient) references of their
        # own, so drop them whole before looking for anything fetchable.
        data_url = re.compile(r"""url\(\s*(?:"data:[^"]*"|'data:[^']*')\s*\)""")
        offenders = []
        for spell in self.spells:
            css = data_url.sub("", spell["previewCss"])
            for url in re.findall(r"""url\(\s*['"]?([^)'"]+)""", css):
                offenders.append(f"{spell['id']} → {url}")
        self.assertEqual(offenders, [], f"previewCss loads assets that are not served: {offenders}")

    def test_preview_html_is_not_empty(self):
        empty = [s["id"] for s in self.spells if not s["previewHtml"].strip()]
        self.assertEqual(empty, [], f"spells with no preview markup: {empty}")

    def test_preview_css_targets_something_in_the_preview_markup(self):
        """A preview whose markup matches none of the spell's own class
        selectors renders the sandbox default, not the spell."""
        orphans = []
        for spell in self.spells:
            classes = set(class_names(spell["previewCss"]))
            if not classes:
                continue  # element/pseudo-only spell, nothing to correlate
            if is_explanatory_only(spell["previewHtml"]):
                continue
            if not (classes & markup_classes(spell["previewHtml"])):
                orphans.append(f"{spell['id']} ({spell['title']})")
        self.assertEqual(
            orphans, [],
            f"preview markup matches none of the spell's classes: {orphans}",
        )


class MarkdownRenderingTest(unittest.TestCase):
    """The XSS-safe description renderer used to live in public/app.js (inlineMd).
    It now lives in scripts/build.py (inline_md_to_html) and is applied at build time."""

    def setUp(self):
        self.render = inline_md_to_html
        self.spells = load_catalogue()["spells"]

    def test_marked_descriptions_produce_only_code_and_strong(self):
        bad = []
        for spell in self.spells:
            desc = spell.get("description") or ""
            if not re.search(r"`[^`]+`|\*\*[^*]+\*\*", desc):
                continue
            html_out = self.render(desc)
            tag_re = re.compile(r"<(?!/?(code|strong)\b)([a-zA-Z][\w-]*)")
            stray = sorted(set(tag_re.findall(html_out)))
            if stray:
                bad.append(f"{spell['id']}: produced {stray}")
        self.assertEqual(bad, [], f"Disallowed HTML elements rendered: {bad}")

    def test_code_spans_and_bold_runs_survive_intact(self):
        bad = []
        for spell in self.spells:
            desc = spell.get("description") or ""
            if not re.search(r"`[^`]+`|\*\*[^*]+\*\*", desc):
                continue
            html_out = self.render(desc)
            want_codes = [html.escape(c, quote=False) for c in re.findall(r"`([^`]+)`", desc)]
            got_codes = re.findall(r"<code>([^<]+)</code>", html_out)
            want_bolds = [html.escape(b, quote=False) for b in re.findall(r"\*\*([^*]+(?:\*(?!\*)[^*]*)*)\*\*", desc)]
            got_bolds = re.findall(r"<strong>([^<]+)</strong>", html_out)
            if got_codes != want_codes or got_bolds != want_bolds:
                bad.append(f"{spell['id']}: codes={got_codes} vs {want_codes}, bolds={got_bolds} vs {want_bolds}")
        self.assertEqual(bad, [], f"Markdown spans corrupted: {bad}")

    def test_html_tags_in_markdown_are_escaped(self):
        raw = "Uses `<details>` and `<dialog>` elements."
        rendered = self.render(raw)
        self.assertIn("<code>&lt;details&gt;</code>", rendered)
        self.assertIn("<code>&lt;dialog&gt;</code>", rendered)
        self.assertNotIn("<details>", rendered)


class SyntaxHighlightingTest(unittest.TestCase):
    """Build-time token highlighters for CSS and HTML."""

    def test_highlight_css_produces_token_spans(self):
        css = ".card { color: #fff; background: oklch(0.5 0.2 30); }"
        hl = highlight_css(css)
        self.assertIn('class="tok-punct"', hl)
        self.assertIn('class="tok-prop"', hl)
        self.assertIn('class="tok-num"', hl)

    def test_highlight_html_produces_token_spans(self):
        html_src = '<button class="btn-primary" type="button">Click</button>'
        hl = highlight_html(html_src)
        self.assertIn('class="tok-tag"', hl)
        self.assertIn('class="tok-attr"', hl)
        self.assertIn('class="tok-str"', hl)


class EmittedHtmlTest(unittest.TestCase):
    """public/index.html is a fully pre-rendered static catalogue with zero blocking JS."""

    def setUp(self):
        self.html = INDEX_HTML.read_text(encoding="utf-8")
        self.spells = load_catalogue()["spells"]

    def test_emitted_index_html_contains_every_spell_id(self):
        for spell in self.spells:
            with self.subTest(spell=spell["id"]):
                self.assertIn(f'data-id="{spell["id"]}"', self.html)

    def test_emitted_index_html_contains_every_drawer_popover(self):
        for spell in self.spells:
            with self.subTest(spell=spell["id"]):
                self.assertIn(f'id="drawer-{spell["id"]}"', self.html)
                self.assertIn(f'popovertarget="drawer-{spell["id"]}"', self.html)

    def test_emitted_index_html_has_no_remaining_app_js_or_spells_js_references(self):
        self.assertNotIn('src="./app.js"', self.html)
        self.assertNotIn('src="./spells.js"', self.html)

    def test_emitted_index_html_uses_declarative_shadow_dom_or_iframe(self):
        self.assertIn('shadowrootmode="open"', self.html)
        self.assertIn('class="ds-document"', self.html)

    def test_emitted_index_html_contains_code_tabs(self):
        self.assertIn('name="tabs-ds-1"', self.html)
        self.assertIn('<summary class="code__tab">Modern CSS</summary>', self.html)
        self.assertIn('<summary class="code__tab">CSS for Tailwind v4</summary>', self.html)
        self.assertIn('<summary class="code__tab">Astro Component</summary>', self.html)
        self.assertIn('<summary class="code__tab">HTML</summary>', self.html)

    def test_emitted_index_html_contains_data_features(self):
        self.assertIn('data-features="', self.html)

    def test_tailwind_export_is_global_css_not_fake_utilities(self):
        css = '@view-transition { navigation: auto; }\n:root { color: var(--color-primary); }'
        out = tailwind_for({"css": css})
        self.assertIn("CSS for a Tailwind v4 global stylesheet", out)
        self.assertIn(css, out)
        self.assertNotIn('\n@import "tailwindcss";', out)
        self.assertNotIn("@layer components {", out)
        self.assertEqual(out.count("@view-transition"), 1)

    def test_astro_for_generates_astro_sfc_format(self):
        sample = {
            "id": "ds-1",
            "title": "Shimmer on primary buttons",
            "category": "Interaction",
            "statusLabel": "Baseline",
            "css": ".btn-primary { color: red; }",
            "html": "<button class=\"btn-primary\">Click</button>",
        }
        res = astro_for(sample)
        self.assertTrue(res.startswith("---"))
        self.assertIn("// ds-1 — Shimmer on primary buttons", res)
        self.assertIn("<button class=\"btn-primary\">Click</button>", res)
        self.assertIn("<style>\n.btn-primary { color: red; }\n</style>", res)



class LeanCatalogueTest(unittest.TestCase):
    """The light entrypoint links to isolated content; it does not embed the library."""

    def test_homepage_contains_all_canonical_links(self):
        output = LIGHT_INDEX_HTML.read_text(encoding="utf-8")
        for spell in load_catalogue()["spells"]:
            with self.subTest(spell=spell["id"]):
                self.assertIn(f'href="/spells/{spell["id"]}/"', output)
        self.assertNotIn('shadowrootmode="open"', output)
        self.assertNotIn('id="drawers-layer"', output)
        self.assertIn('href="/classic/"', output)

    def test_homepage_is_small_and_source_free(self):
        output = LIGHT_INDEX_HTML.read_bytes()
        self.assertLess(len(output), 110_000, "The homepage must remain under 110 KB raw HTML")
        self.assertLess(len(output), len(INDEX_HTML.read_bytes()) // 10)
        self.assertNotIn(b'<style', output)
        self.assertNotIn(b'srcdoc=', output)
        self.assertNotIn(b'<pre class="code__view"', output)
        self.assertIn(b'/catalogue.js', output)


class FeatureRegistryAndGuardTest(unittest.TestCase):
    """Late-2026/2027 feature registry, conservative support, and unknown-feature guard."""

    def test_support_as_of_refreshed(self):
        self.assertEqual(SUPPORT_AS_OF, "2026-12-25")
        self.assertEqual(load_catalogue()["supportAsOf"], "2026-12-25")

    def test_late_2026_and_2027_feature_probes(self):
        cases = [
            (
                "anchored-query",
                "@container anchored(fallback: flip-block) { .arrow { rotate: 180deg; } }",
                "",
                "Anchored Flip Arrow",
                "progressive",
                "Progressive",
                {"chrome": "yes", "edge": "yes", "firefox": "no", "safari": "no"},
            ),
            (
                "scroll-target-group",
                ".toc { scroll-target-group: auto; }",
                "<nav class=\"toc\"><a href=\"#s1\">Section 1</a></nav>",
                "CSS Scrollspy",
                "progressive",
                "Progressive",
                {"chrome": "yes", "edge": "yes", "firefox": "no", "safari": "no"},
            ),
            (
                "target-current",
                ".toc a:target-current { font-weight: 700; }",
                "<nav class=\"toc\"><a href=\"#s1\">Section 1</a></nav>",
                "Active Section Link",
                "progressive",
                "Progressive",
                {"chrome": "yes", "edge": "yes", "firefox": "no", "safari": "no"},
            ),
            (
                "css-progress",
                ".hero { --t: progress(100vw, 320px, 1200px); opacity: calc(0.4 + 0.6 * var(--t)); }",
                "<section class=\"hero\">Hero</section>",
                "Fluid Progress Ratio",
                "progressive",
                "Progressive",
                {"chrome": "yes", "edge": "yes", "firefox": "no", "safari": "no"},
            ),
            (
                "style-query",
                "@container style(--variant: accent) { .badge { border-color: currentColor; } }",
                "<span class=\"badge\">New</span>",
                "Style Container Variant",
                "newer",
                "Newer",
                {"chrome": "yes", "edge": "yes", "firefox": "no", "safari": "yes"},
            ),
            (
                "vt-match-element",
                ".card { view-transition-name: match-element; }",
                "<article class=\"card\">Card</article>",
                "Auto Match-Element Transition",
                "progressive",
                "Progressive",
                {"chrome": "yes", "edge": "yes", "firefox": "no", "safari": "no"},
            ),
            (
                "selectedcontent",
                "select, ::picker(select) { appearance: base-select; }",
                "<select><button><selectedcontent></selectedcontent></button><option>A</option></select>",
                "Rich Select Trigger",
                "progressive",
                "Progressive",
                {"chrome": "yes", "edge": "yes", "firefox": "no", "safari": "no"},
            ),
            (
                "linear-easing",
                ".pill { transition: transform 320ms linear(0, 0.25 40%, 1.05 80%, 1); }",
                "<button class=\"pill\">Bounce</button>",
                "Spring Linear Easing",
                "baseline",
                "Baseline",
                {"chrome": "yes", "edge": "yes", "firefox": "yes", "safari": "yes"},
            ),
        ]
        for expected_key, css, markup, title, authored_status, expected_status, expected_browsers in cases:
            with self.subTest(feature=expected_key):
                self.assertIn(expected_key, FEATURE_BROWSERS)
                keys = detect_features(css, markup, title, authored_status)
                self.assertIn(expected_key, keys)
                self.assertEqual(keys[0], expected_key, f"{expected_key} should match ahead of broader rules: {keys}")
                browsers = combine_support(keys)
                self.assertEqual(browsers, expected_browsers)
                self.assertEqual(derive_status(browsers), expected_status)

    def test_no_false_positives_for_gradients_html_progress_and_generic_rules(self):
        # linear-gradient() and repeating-linear-gradient() must NOT trigger linear-easing
        gradient_keys = detect_features(
            ".shimmer { background: linear-gradient(90deg, #111, #333); "
            "border-image: repeating-linear-gradient(45deg, red, blue 10px) 1; }",
            "<div class=\"shimmer\"></div>",
            "Gradient Shimmer",
            "baseline",
        )
        self.assertEqual(gradient_keys, ["baseline"])

        # HTML <progress> and CSS progress selector must NOT trigger css-progress
        progress_el_keys = detect_features(
            "progress { inline-size: 100%; block-size: 0.5rem; }",
            "<progress value=\"50\" max=\"100\"></progress>",
            "Themed `<progress>`",
            "baseline",
        )
        self.assertEqual(progress_el_keys, ["baseline"])

        # Generic size container query must NOT trigger anchored-query or style-query
        size_container_keys = detect_features(
            "@container (inline-size > 30rem) { .card { display: grid; } }",
            "<div class=\"card\"></div>",
            "Responsive Card",
            "baseline",
        )
        self.assertEqual(size_container_keys, ["container"])

        # Generic named view transition must NOT trigger vt-match-element
        named_vt_keys = detect_features(
            ".hero { view-transition-name: hero-card; }",
            "<div class=\"hero\"></div>",
            "Named View Transition",
            "baseline",
        )
        self.assertEqual(named_vt_keys, ["view-transitions-same"])

    def test_unknown_feature_guard_rejects_unregistered_progressive_and_supports_spells(self):
        progressive_spell = {
            "id": "ds-999",
            "title": "Future 2027 Feature",
            "status": "progressive",
            "statusLabel": "Progressive",
            "css": ".future { future-layout-mode: magic; }",
            "html": "<div class=\"future\"></div>",
        }
        keys = detect_features(
            progressive_spell["css"],
            progressive_spell["html"],
            progressive_spell["title"],
            progressive_spell["status"],
        )
        self.assertEqual(keys, ["baseline"])
        with self.assertRaises(ValueError) as ctx:
            guard_unknown_features(progressive_spell, keys)
        self.assertIn("ds-999", str(ctx.exception))
        self.assertIn("FEATURE_BROWSERS", str(ctx.exception))

        supports_spell = {
            "id": "ds-998",
            "title": "Guarded Future Feature",
            "status": "baseline",
            "statusLabel": "Baseline",
            "css": "@supports (future-prop: 1) { .x { future-prop: 1; } }",
            "html": "<div class=\"x\"></div>",
        }
        supports_keys = detect_features(
            supports_spell["css"],
            supports_spell["html"],
            supports_spell["title"],
            supports_spell["status"],
        )
        self.assertEqual(supports_keys, ["baseline"])
        with self.assertRaises(ValueError) as ctx:
            guard_unknown_features(supports_spell, supports_keys)
        self.assertIn("ds-998", str(ctx.exception))

        # Baseline spell without @supports (even with @supports in a comment) passes cleanly
        baseline_spell = {
            "id": "ds-997",
            "title": "Plain Baseline Spell",
            "status": "baseline",
            "statusLabel": "Baseline",
            "css": "/* no @supports needed */\n.plain { color: inherit; }",
            "html": "<div class=\"plain\"></div>",
        }
        guard_unknown_features(baseline_spell, ["baseline"])

        # Recognized Progressive spell passes cleanly
        recognized_spell = {
            "id": "ds-996",
            "title": "Recognized Scroll Target Group",
            "status": "progressive",
            "statusLabel": "Progressive",
            "css": "@supports (scroll-target-group: auto) { .toc { scroll-target-group: auto; } }",
            "html": "<nav class=\"toc\"></nav>",
        }
        recognized_keys = detect_features(
            recognized_spell["css"],
            recognized_spell["html"],
            recognized_spell["title"],
            recognized_spell["status"],
        )
        self.assertEqual(recognized_keys, ["scroll-target-group"])
        guard_unknown_features(recognized_spell, recognized_keys)

    def test_build_cli_fails_fast_on_unknown_progressive_spell(self):
        with tempfile.TemporaryDirectory() as tmp:
            sandbox = Path(tmp)
            shutil.copytree(ROOT / "scripts", sandbox / "scripts")
            (sandbox / "public").mkdir()
            (sandbox / "README.md").write_text(
                "# Design Spells\n\n"
                "# Spells\n\n"
                "## Interaction\n\n"
                "### 999. Unregistered Experimental Spell\n"
                "*Interaction · Progressive · 0 JS*\n\n"
                "Uses an unregistered 2027 property.\n\n"
                "```html\n<div class=\"x\"></div>\n```\n\n"
                "```css\n.x { future-unregistered-prop: 1; }\n```\n",
                encoding="utf-8",
            )
            result = subprocess.run(
                [sys.executable, "scripts/build.py"],
                cwd=sandbox, capture_output=True, text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("ds-999", result.stderr)
            self.assertIn("FEATURE_BROWSERS", result.stderr)

if __name__ == "__main__":
    unittest.main(verbosity=2)
