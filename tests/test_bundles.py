"""Dependency-aware integration export must be deterministic and honest."""

import json
import unittest
from html.parser import HTMLParser
from pathlib import Path

from scripts.build import DOCUMENT_TOKENS
from scripts.build_bundle import (
    DOCUMENT_EFFECT_IDS,
    ROOT_SCROLL_IDS,
    ROOT_SCROLL_RULE,
    render_bundle,
    resolve_tokens,
)

ROOT = Path(__file__).resolve().parents[1]
CATALOGUE = json.loads((ROOT / "public" / "spells.json").read_text(encoding="utf-8"))


class DocumentStructure(HTMLParser):
    def __init__(self):
        super().__init__()
        self.start_tags = []
        self.doctypes = []

    def handle_starttag(self, tag, attrs):
        self.start_tags.append(tag)

    def handle_decl(self, decl):
        self.doctypes.append(decl)


class IntegrationBundleTest(unittest.TestCase):
    def test_token_closure_includes_dependencies_but_not_unused_registry(self):
        registry = ":root { --primary: var(--secondary); --secondary: #123; --unused: black; }"
        selected, missing = resolve_tokens(
            ".widget { color: var(--primary); border: var(--local); }"
            ".widget { --local: 1px; }",
            "<div class='widget'></div>",
            registry,
        )
        self.assertEqual(list(selected), ["--primary", "--secondary"])
        self.assertEqual(missing, [])
        self.assertNotIn("--unused", selected)

    def test_unknown_project_values_are_not_silently_resolved(self):
        source = render_bundle({
            "id": "ds-test", "title": "Test", "html": "<div class='x'></div>",
            "previewHtml": "<p>fixture</p>", "css": ".x { color: var(--brand-accent); }",
        }, DOCUMENT_TOKENS)
        self.assertIn("--brand-accent", source)
        self.assertIn("Project variables not defined", source)
        self.assertNotIn("<script", source)

    def test_all_150_generated_bundles_match_canonical_sources(self):
        for spell in CATALOGUE["spells"]:
            sid = spell["id"]
            with self.subTest(spell=sid):
                path = ROOT / "public" / "bundle" / f"{sid}.txt"
                self.assertTrue(path.is_file())
                source = path.read_text(encoding="utf-8")
                self.assertEqual(source, render_bundle(spell, DOCUMENT_TOKENS))
                self.assertIn(spell["css"].strip(), source)
                self.assertTrue(source.startswith("<!doctype html>\n"))
                self.assertNotIn("<script", source.lower())
                self.assertNotIn("*, *::before, *::after { box-sizing", source)
                if spell["html"].strip():
                    self.assertIn(spell["html"].strip(), source)
                    self.assertIn("Authored markup from README.md", source)
                else:
                    self.assertIn("Demo fixture, NOT authored component markup", source)
                selected, missing = resolve_tokens(
                    spell["css"], spell["html"] or spell["previewHtml"], DOCUMENT_TOKENS
                )
                for name in selected:
                    self.assertIn(f"  {name}: ", source)
                if missing:
                    self.assertIn("Project variables not defined", source)
                    for name in missing:
                        self.assertIn(name, source)

    def test_all_bundles_are_clean_single_documents_without_catalogue_chrome(self):
        for spell in CATALOGUE["spells"]:
            sid = spell["id"]
            with self.subTest(spell=sid):
                source = (ROOT / "public" / "bundle" / f"{sid}.txt").read_text(encoding="utf-8")
                parsed = DocumentStructure()
                parsed.feed(source)
                self.assertEqual(parsed.doctypes, ["doctype html"])
                for tag in ("html", "head", "body", "style"):
                    self.assertEqual(parsed.start_tags.count(tag), 1, f"{sid}: expected one {tag}")
                self.assertNotIn("script", parsed.start_tags)
                self.assertNotIn("iframe", parsed.start_tags)
                self.assertNotIn("link", parsed.start_tags)
                self.assertNotIn('href="/spell-pages.css"', source)
                self.assertNotIn('class="site-head"', source)
                self.assertNotIn("*,*::before,*::after {box-sizing:border-box}", source)
                self.assertNotIn("html {scroll-behavior:smooth}", source)

    def test_root_scroll_state_is_opt_in_and_document_effect_is_labelled(self):
        first = (ROOT / "public" / "bundle" / "ds-1.txt").read_text(encoding="utf-8")
        scroll = (ROOT / "public" / "bundle" / "ds-43.txt").read_text(encoding="utf-8")
        transition = (ROOT / "public" / "bundle" / "ds-14.txt").read_text(encoding="utf-8")
        self.assertNotIn("html { container-type: scroll-state; overflow: auto; }", first)
        self.assertIn("html { container-type: scroll-state; overflow: auto; }", scroll)
        self.assertIn("needs both linked HTML documents", transition)
        self.assertNotIn("--space-8:", first)

    def test_spells_json_dependency_metadata_matches_bundle_resolver(self):
        for spell in CATALOGUE["spells"]:
            sid = spell["id"]
            with self.subTest(spell=sid):
                authored = str(spell.get("html") or "").strip()
                markup = authored or str(spell.get("previewHtml") or "").strip()
                selected, missing = resolve_tokens(
                    str(spell.get("css") or "").strip(), markup, DOCUMENT_TOKENS
                )
                self.assertEqual(spell["resolvedTokens"], selected)
                self.assertEqual(spell["missingVariables"], missing)
                self.assertEqual(
                    spell["requiresColorScheme"],
                    any("light-dark(" in v for v in selected.values()),
                )
                if sid in ROOT_SCROLL_IDS:
                    self.assertEqual(spell["rootPrerequisites"], [ROOT_SCROLL_RULE])
                else:
                    self.assertEqual(spell["rootPrerequisites"], [])
                if sid in DOCUMENT_EFFECT_IDS:
                    self.assertTrue(spell["documentNotes"])
                else:
                    self.assertEqual(spell["documentNotes"], [])


if __name__ == "__main__":
    unittest.main()
