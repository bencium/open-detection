"""CLI: `aidetect inspect FILE` — JSON to stdout, --html report, visible refusals.

The inspect command must work with zero heavy dependencies installed: only the
provenance pipeline (stdlib) and click. Legacy commands keep their own deps
but must not tax `inspect` with their imports.
"""

import json

from click.testing import CliRunner

from aidetect.cli import cli


def run(*args):
    return CliRunner().invoke(cli, list(args))


class TestInspect:
    def test_json_report_on_clean_file(self, tmp_path):
        p = tmp_path / "clean.txt"
        p.write_text("A perfectly ordinary short sentence.", encoding="utf-8")
        res = run("inspect", str(p))
        assert res.exit_code == 0, res.output
        report = json.loads(res.output)
        assert report["integrity"] == "CLEAN"
        assert report["provenance"] == "INDETERMINATE"  # far too short

    def test_planted_zwsp_is_found_and_located(self, tmp_path):
        p = tmp_path / "sneaky.txt"
        p.write_text("ab​cd", encoding="utf-8")
        report = json.loads(run("inspect", str(p)).output)
        assert report["integrity"] == "OBFUSCATION_SUSPECTED"
        assert report["findings"][0]["char_start"] == 2

    def test_html_output_is_written(self, tmp_path):
        p = tmp_path / "doc.md"
        p.write_text("Some markdown body.", encoding="utf-8")
        out = tmp_path / "report.html"
        res = run("inspect", str(p), "--html", str(out))
        assert res.exit_code == 0, res.output
        assert "survival" in out.read_text(encoding="utf-8").lower()

    def test_unsupported_extension_is_a_visible_refusal(self, tmp_path):
        p = tmp_path / "report.docx"
        p.write_bytes(b"PK\x03\x04")
        res = run("inspect", str(p))
        assert res.exit_code != 0
        assert ".docx" in res.output

    def test_malformed_utf8_is_a_visible_refusal(self, tmp_path):
        p = tmp_path / "broken.txt"
        p.write_bytes(b"ok \xff\xfe not ok")
        res = run("inspect", str(p))
        assert res.exit_code != 0
        assert "UTF-8" in res.output
