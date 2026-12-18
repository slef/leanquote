"""Regression cases for quoting many declarations in a paper."""

import re
import time

from export_support import export_files
from tex_support import ENGINE, TexTestCase


class PaperTests(TexTestCase):
    def test_large_listing_reaches_last_line(self):
        lines = ["def value : Nat := by"] + ["  -- a line of proof commentary"] * 1000 + ["  exact 42"]
        snippets, log = self.compile_tex({"A.lean": "\n".join(lines) + "\n"},
            r"\leanquote[file=A.lean,verify=false]{value}", preamble=r"""
\makeatletter
\lst@AddToHook{OutputBox}{\ifnum\lst@lineno=1002\relax
  \typeout{LAST-LINE:\the\lst@token}\fi}
\makeatother
""")
        self.assertEqual(snippets, ["\n".join(lines)])
        self.assertIn("LAST-LINE:exact", log)

    def test_source_index_benchmark(self):
        # 350 lines, about 16 KB. Count scans independently of CPU speed.
        declarations = [
            f"def value{i} : Nat :=\n  {i}" for i in range(26)
        ]
        lines = ["import Init", "namespace Demo"]
        for i, decl in enumerate(declarations):
            lines.extend([f"/-- Value {i}."] + ["A line of documentation for the benchmark fixture."] * 9
                         + ["-/"] + decl.splitlines())
        lines.extend(["end Demo"] + [""] * 9)
        self.assertEqual(len(lines), 350)
        body = "\n".join(
            rf"\leanquote[file={path},verify=false]{{Demo.value{i}}}"
            for i, path in enumerate(["A.lean", "./A.lean"] * 13)
        )
        start = time.monotonic()
        snippets, log = self.compile_tex({"A.lean": "\n".join(lines) + "\n"}, body, preamble=r"""
\ExplSyntaxOn
\cs_new_eq:NN \paperindex \__leanquote_index_source:n
\cs_set_protected:Npn \__leanquote_index_source:n #1
  { \typeout{SOURCE-SCAN} \paperindex{#1} }
\ExplSyntaxOff
""")
        elapsed = time.monotonic() - start
        self.assertEqual(log.count("SOURCE-SCAN"), 1)
        self.assertEqual(snippets, declarations)
        # Generous headroom for slow CI machines and font cache initialization.
        self.assertLess(elapsed, 30, f"{ENGINE} took {elapsed:.2f}s for 26 quotes")

    def test_export_cache_and_verification_options(self):
        snippets, log = self.compile_tex(export_files(), r"""
\leanquote[file=A.leanquote,verify=false]{value}
\leanquote[file=A.lean]{value}
\leanquote[file=./A.leanquote]{value}
\leanquote[file=A.leanquote,source=B.lean,verify=true]{value}
""", preamble=r"""
\ExplSyntaxOn
\cs_new_eq:NN \paperload \__leanquote_index_export:n
\cs_set_protected:Npn \__leanquote_index_export:n #1 { \typeout{EXPORT-SCAN} \paperload{#1} }
\cs_new_eq:NN \papercompare \__leanquote_compare_uncached:n
\cs_set_protected:Npn \__leanquote_compare_uncached:n #1 { \typeout{COMPARE-SCAN} \papercompare{#1} }
\cs_new_eq:NN \papercheck \__leanquote_check_build_uncached:
\cs_set_protected:Npn \__leanquote_check_build_uncached: { \typeout{BUILD-SCAN} \papercheck }
\ExplSyntaxOff
""")
        self.assertEqual(snippets, ["def value : Nat := 1"] * 4)
        self.assertEqual(log.count("EXPORT-SCAN"), 1)
        self.assertEqual(log.count("COMPARE-SCAN"), 1)
        self.assertEqual(log.count("BUILD-SCAN"), 2)  # auto and strict
        self.assertEqual(log.count("LEANQUOTE-BADGE:UNVERIFIED"), 1)

    def test_indentation(self):
        # Record the position at shipout, after all glue and box adjustments.
        code = "  let x\n  ∃ x\n  ∀ x\n  ¬ x\n    let x\n    ∃ x\n"
        _, log = self.compile_tex({"A.lean": code},
            r"\lstinputlisting[style=leanquote]{A.lean}", preamble=r"""
\makeatletter
\ifdefined\pdfsavepos\else
  \let\pdfsavepos\savepos \let\pdflastxpos\lastxpos
\fi
\lst@AddToHook{OutputBox}{%
  \ifnum\lst@lineno<5 \count@=2 \else \count@=4 \fi
  \ifnum\numexpr\lst@column-\lst@pos\relax=\count@
    \pdfsavepos\write16{PAPER-X:\the\pdflastxpos}%
    \lst@ifwhitespace\typeout{UNEXPECTED-WHITESPACE}\fi
  \fi}
\makeatother
""")
        positions = list(map(int, re.findall(r"PAPER-X:(\d+)", log)))
        self.assertEqual(len(positions), 6)
        self.assertEqual(positions[:4], [positions[0]] * 4)
        self.assertEqual(positions[4], positions[5])
        self.assertGreater(positions[4], positions[0])
        self.assertNotIn("UNEXPECTED-WHITESPACE", log)

    def test_unicode_additions(self):
        _, log = self.compile_tex({"A.lean": "def x := ℝ ↑ ↓ ⇑ ⇓ ↪ ′ − 𝓟 𝒟 ℕ\n-- “x” ‘x’\n"},
            r"\leanquote[file=A.lean,verify=false]{x}", preamble=r"""
\leanquoteaddunicode{𝒟}{\typeout{SCRIPT-D}\mathcal{D}}
\leanquoteaddunicode{𝓟}{\typeout{SCRIPT-P}\boldsymbol{\mathcal{P}}}
""")
        self.assertIn("SCRIPT-D", log)
        self.assertIn("SCRIPT-P", log)
        self.assertNotIn("Missing character:", log)

    def test_math_font_load_order(self):
        pdftex = ENGINE == "pdflatex"
        fonts = (r"\usepackage{libertine}\usepackage[libertine]{newtxmath}\usepackage{zi4}"
                 if pdftex else r"\usepackage{unicode-math}")
        for order in ["before_package", "preamble"]:
            with self.subTest(order=order):
                _, log = self.compile_tex({"A.lean": "/-- A “comment”. -/\ndef x := ℝ\n"},
                    r"\leanquote[file=A.lean,verify=false,doc]{x}", fontenc=pdftex, **{order: fonts})
                self.assertNotIn("zi4/m/it", log)
                self.assertNotIn("amssymb.sty", log)

    def test_source_variable_alias(self):
        source = """namespace Demo
variable {P : Set Space}
variable (x y : Nat) {z : Nat}
variable [inst : Inhabited Space]
def P := 1
end Demo
"""
        snippets, log = self.compile_tex({"A.lean": source}, r"""
\leanquote{variable.P}
\leanquote{Demo.variable.x}
\leanquote{variable.inst}
\leanquote{P}
""", preamble=r"\leanquotesetup{file=A.lean,verify=false}")
        self.assertEqual(snippets, source.splitlines()[1:5])
        self.assertNotIn("ambiguous", log)

    def test_source_variable_alias_excludes_types(self):
        source = "variable [inst : Inhabited Space]\nvariable (f : (y : Nat) → Nat)\n"
        for name in ("Inhabited", "y"):
            with self.subTest(name=name):
                _, log = self.compile_tex({"A.lean": source},
                    r"\leanquote[file=A.lean,verify=false]{variable." + name + "}", success=False)
                self.assertIn("not found", log)

    def test_anonymous_instance_and_field_docs(self):
        inst = "instance {P : Set Space} : SetLike (Facet P) Space :=\n  sorry"
        data = "structure Data where\n  /-- Field /- nested -/\n  doc. -/\n  x : Nat"
        source = "namespace Demo\n" + inst + "\n/-- Data. -/\n" + data + "\nend Demo\n"
        snippets, _ = self.compile_tex({"A.lean": source}, r"""
\leanquote{instance.SetLike}
\leanquote[doc,fielddoc=false]{Data}
\leanquote{Data}
""", preamble=r"\leanquotesetup{file=A.lean,verify=false}")
        self.assertEqual(snippets, [inst, "/-- Data. -/\nstructure Data where\n  x : Nat", data])

    def test_breakable_scope(self):
        _, log = self.compile_tex({"A.lean": "def x := 1\n"}, r"""
\leanquote{x}
\leanquote[breakable]{x}
\leanquote{x}
""", preamble=r"""
\leanquotesetup{file=A.lean,verify=false,box,breakable=false}
\makeatletter
\tcbset{before upper={\iftcb@isbreakable\typeout{BOX-SPLIT:YES}\else\typeout{BOX-SPLIT:NO}\fi}}
\makeatother
""")
        self.assertEqual(re.findall(r"BOX-SPLIT:(YES|NO)", log), ["NO", "YES", "NO"])
