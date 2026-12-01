#!/usr/bin/env python3
"""Tests for the simcrux.yaml checks in tools/edacrux-pack-verify.

Run: python3 -m unittest discover -s tools/tests

Every SimCrux pack ships the project a student opens in SimCrux. These tests run
the checker over the committed packs and over damaged copies of them, so a check
that cannot fail would be caught, and pin the YAML subset the checker reads.
"""
from __future__ import annotations

import importlib.machinery
import importlib.util
import pathlib
import shutil
import tempfile
import unittest

TOOLS = pathlib.Path(__file__).resolve().parent.parent
REPO = TOOLS.parent
PACKS = REPO / "packs"
REGRESSION_PACKS = ("regression-hello-world", "flaky-test-hunt", "uart-verification",
                    "spi-bringup", "cdc-soc-capstone",
                    "verification-methodology-capstone")
FLOW_PACKS = ("fpga-timing-slow-path", "sky130-read-your-run")


def _load():
    path = str(TOOLS / "edacrux-pack-verify")
    loader = importlib.machinery.SourceFileLoader("pack_verify_simcrux", path)
    spec = importlib.util.spec_from_loader("pack_verify_simcrux", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


pv = _load()


def simcrux_packs() -> list[str]:
    return sorted(p.parent.name for p in PACKS.glob("*/pack.yaml")
                  if "product: simcrux" in p.read_text())


class CommittedPacks(unittest.TestCase):
    def test_every_simcrux_pack_is_one_of_the_known_eight(self):
        self.assertEqual(simcrux_packs(), sorted(REGRESSION_PACKS + FLOW_PACKS))

    def test_every_simcrux_pack_has_a_project_that_passes(self):
        for name in REGRESSION_PACKS + FLOW_PACKS:
            r = pv.verify_pack(PACKS / name)
            project = [c for c in r.checks if "simcrux.yaml" in c[0]]
            self.assertGreaterEqual(len(project), 5, name)
            self.assertEqual([c for c in project if not c[1]], [], name)

    def test_a_regression_project_reads_every_recorded_verdict(self):
        r = pv.verify_pack(PACKS / "regression-hello-world")
        reads = [c for c in r.checks if "reads" in c[0] and "verdict" in c[0]]
        self.assertEqual(len(reads), 6)

    def test_the_flaky_project_covers_the_seed_grid(self):
        r = pv.verify_pack(PACKS / "flaky-test-hunt")
        grid = [c for c in r.checks if "on every seed" in c[0]]
        self.assertEqual(len(grid), 3)
        self.assertTrue(all(c[1] for c in grid))


class Damaged(unittest.TestCase):
    """Copy a pack, break its simcrux.yaml, and the checker must say so."""

    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)

    def copy(self, name: str) -> pathlib.Path:
        dst = self.tmp / name
        shutil.copytree(PACKS / name, dst)
        return dst

    def edit(self, pack: pathlib.Path, old: str, new: str) -> None:
        path = pack / "simcrux.yaml"
        text = path.read_text()
        self.assertIn(old, text)
        path.write_text(text.replace(old, new, 1))

    def failures(self, pack: pathlib.Path) -> list[str]:
        return [c[0] for c in pv.verify_pack(pack).failures]

    def assertFails(self, pack: pathlib.Path, fragment: str) -> None:
        fails = self.failures(pack)
        self.assertTrue(any(fragment in f for f in fails), fails)

    def test_a_simcrux_pack_without_a_project_fails(self):
        pack = self.copy("regression-hello-world")
        (pack / "simcrux.yaml").unlink()
        self.assertFails(pack, "simcrux.yaml present")

    def test_a_flow_pack_without_a_project_fails(self):
        pack = self.copy("fpga-timing-slow-path")
        (pack / "simcrux.yaml").unlink()
        self.assertFails(pack, "simcrux.yaml present")

    def test_an_unquoted_version_fails(self):
        # SimCrux reads `version` as a string; `version: 1` is an integer.
        pack = self.copy("regression-hello-world")
        self.edit(pack, 'version: "1"', "version: 1")
        self.assertFails(pack, 'version is the string "1"')

    def test_a_project_with_no_suite_and_no_flow_entry_fails(self):
        pack = self.copy("sky130-read-your-run")
        text = (pack / "simcrux.yaml").read_text()
        head = text.split("flow:")[0]
        (pack / "simcrux.yaml").write_text(head + "flow:\n  ingest:\n"
                                           "    - fixtures/flow/runs/path_adder\n")
        self.assertFails(pack, "at least one suite or flow entry")

    def test_a_missing_source_fails(self):
        pack = self.copy("uart-verification")
        self.edit(pack, "- src/uart_tx.v", "- src/uart_txx.v")
        self.assertFails(pack, "source src/uart_txx.v is in the pack")

    def test_a_source_outside_the_pack_fails(self):
        pack = self.copy("uart-verification")
        self.edit(pack, "- src/uart_tx.v", "- ../uart-lab/src/uart_tx.v")
        self.assertFails(pack, "is in the pack")

    def test_a_top_that_no_source_declares_fails(self):
        pack = self.copy("spi-bringup")
        self.edit(pack, "top: tb_spi", "top: tb_spi_typo")
        self.assertFails(pack, "top tb_spi_typo is a module in its sources")

    def test_a_test_with_no_simulator_fails(self):
        pack = self.copy("cdc-soc-capstone")
        self.edit(pack, "  simulator: icarus\n", "")
        self.assertFails(pack, "runs on a SimCrux simulator")

    def test_an_unknown_detector_type_fails(self):
        pack = self.copy("regression-hello-world")
        self.edit(pack, "type: regex", "type: regexp")
        self.assertFails(pack, "pass_fail type is one SimCrux has")

    def test_a_regex_that_does_not_compile_fails(self):
        pack = self.copy("regression-hello-world")
        self.edit(pack, "'^RESULT add_basic PASS$'", "'^RESULT (add_basic PASS$'")
        self.assertFails(pack, "pass_pattern compiles")

    def test_a_pattern_that_misses_its_line_leaves_a_verdict_unread(self):
        pack = self.copy("verification-methodology-capstone")
        self.edit(pack, "'^RESULT sub PASS$'", "'^RESULT subtract PASS$'")
        self.assertFails(pack, "reads sub's verdict")

    def test_a_pattern_that_reads_every_line_does_not_count(self):
        pack = self.copy("verification-methodology-capstone")
        self.edit(pack, "'^RESULT and PASS$'", "'^RESULT \\w+ PASS$'")
        self.assertFails(pack, "reads and's verdict")

    def test_a_seed_missing_from_the_grid_fails(self):
        pack = self.copy("flaky-test-hunt")
        text = (pack / "simcrux.yaml").read_text()
        last = "      - {name: seed_5, top: tb_sat, seed: 5}\n"
        idx = text.rindex(last)  # the random_stress suite's seed 5
        (pack / "simcrux.yaml").write_text(text[:idx] + text[idx + len(last):])
        self.assertFails(pack, "runs random_stress on every seed")

    def test_a_negative_seed_fails(self):
        pack = self.copy("flaky-test-hunt")
        self.edit(pack, "seed: 1}", "seed: -1}")
        self.assertFails(pack, "seed is a non-negative integer")

    def test_a_flow_ingest_that_is_not_in_the_pack_fails(self):
        pack = self.copy("fpga-timing-slow-path")
        self.edit(pack, "- fixtures/flow/runs/path_adder", "- fixtures/flow/runs/other")
        self.assertFails(pack, "flow.ingest fixtures/flow/runs/other is in the pack")

    def test_an_unknown_flow_kind_fails(self):
        pack = self.copy("fpga-timing-slow-path")
        self.edit(pack, "kind: nextpnr", "kind: vivado")
        self.assertFails(pack, "has a name and a kind SimCrux runs")

    def test_yaml_the_checker_cannot_read_fails_rather_than_being_misread(self):
        pack = self.copy("regression-hello-world")
        self.edit(pack, "defaults:\n  simulator: icarus\n",
                  "defaults: &d\n  simulator: icarus\n")
        self.assertFails(pack, "simcrux.yaml parses")


class YamlSubset(unittest.TestCase):
    def test_block_maps_lists_and_scalars(self):
        doc = pv.parse_yaml_subset(
            'version: "1"  # a comment\n'
            "a:\n"
            "  b: 3\n"
            "  c: true\n"
            "  d: ~\n"
            "  e: 'it''s # not a comment'\n"
            "list:\n"
            "  - x\n"
            "  - name: n\n"
            "    top: t\n"
            "same_indent:\n"
            "- 1\n"
            "- 2.5\n"
            "flow: [a, 'b, c', 3]\n"
            "map: {name: seed_1, seed: 1}\n")
        self.assertEqual(doc, {
            "version": "1",
            "a": {"b": 3, "c": True, "d": None, "e": "it's # not a comment"},
            "list": ["x", {"name": "n", "top": "t"}],
            "same_indent": [1, 2.5],
            "flow": ["a", "b, c", 3],
            "map": {"name": "seed_1", "seed": 1},
        })

    def test_unsupported_constructs_are_refused_with_a_line(self):
        for text in ("a: &x 1\n", "a: *x\n", "a: |\n  text\n", "a: !tag 1\n",
                     "a: 1\n  b: 2\n", "a: 1\na: 2\n", "a: [1, [2]]\n",
                     "a: 1\n---\nb: 2\n", "\ta: 1\n"):
            with self.assertRaises(pv.YamlSubsetError, msg=repr(text)):
                pv.parse_yaml_subset(text)


if __name__ == "__main__":
    unittest.main()
