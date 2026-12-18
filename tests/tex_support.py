"""Small end-to-end TeX runner shared by regression tests."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
ENGINE = os.environ.get("LEANQUOTE_TEX_ENGINE", "pdflatex")


# Record the exact lines passed to the renderer only in test documents.
CAPTURE = r"""
\ExplSyntaxOn
\iow_new:N \g_test_capture_iow
\cs_new_eq:NN \test_listing:n \__leanquote_listing:n
\cs_set_protected:Npn \__leanquote_listing:n #1
  {
    \iow_open:Nn \g_test_capture_iow { capture-\int_use:N \g__leanquote_count_int .txt }
    \seq_map_inline:Nn \l__leanquote_listing_seq { \iow_now:Nn \g_test_capture_iow {##1} }
    \iow_close:N \g_test_capture_iow
    \test_listing:n {#1}
  }
\ExplSyntaxOff
"""


def captured_quotes(work):
    generated = list(work.glob("*-leanquote-*.lean"))
    if generated:
        raise AssertionError(f"Unexpected temporary listings: {generated}")
    paths = sorted(work.glob("capture-*.txt"), key=lambda path: int(path.stem.split("-")[1]))
    return [path.read_text(encoding="utf-8").strip() for path in paths]


class TexTestCase(unittest.TestCase):
    def compile_tex(self, files, body, *, preamble="", before_package="", fontenc=True, success=True):
        with tempfile.TemporaryDirectory(prefix="leanquote-regression-") as directory:
            work = Path(directory)
            shutil.copyfile(ROOT / "latex" / "leanquote.sty", work / "leanquote.sty")
            for filename, content in files.items():
                path = work / filename
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding="utf-8")
            source = "\n".join([
                r"\documentclass{article}",
                r"\usepackage[T1]{fontenc}" if fontenc else "",
                before_package, r"\usepackage{leanquote}", CAPTURE,
                r"\leanquotesetup{box=false}",
                r"\renewcommand{\leanquotebadgetext}[1]{\typeout{LEANQUOTE-BADGE:#1}}",
                preamble, r"\begin{document}", body, r"\end{document}", "",
            ])
            (work / "test.tex").write_text(source, encoding="utf-8")
            result = subprocess.run(
                [ENGINE, "-halt-on-error", "-interaction=nonstopmode", "test.tex"],
                cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace", timeout=90,
            )
            self.assertEqual(result.returncode == 0, success, result.stdout[-6000:])
            return captured_quotes(work), result.stdout
