"""Publication settings, verification boundaries and end-of-run reporting."""

from export_support import export_files
from test_locations import SOURCE, export
from tex_support import TexTestCase


class PolicyTests(TexTestCase):
    def test_export_modes(self):
        files = export_files(axioms="sorryAx")
        snippets, log = self.compile_tex(files, r"""
\leanquote{value}
\leanquote[export=never,olean=A.olean]{value}
\leanquote[export=required,verify=false]{value}
\leanquote{value}
""", preamble=r"\leanquotesetup{file=A.lean}")
        self.assertEqual(len(snippets), 4)
        self.assertEqual(log.count("LEANQUOTE-BADGE:USES SORRY"), 2)
        self.assertIn("build only: 1", log)
        self.assertIn("unchecked: 1", log)
        self.compile_tex({"A.leanquote": files["A.leanquote"]},
                         r"\leanquote[file=A.leanquote,export=required]{value}")
        files["A.lean"] = "def value := 7\n"
        for filename in ["A.lean", "A.leanquote", "B.lean"]:
            with self.subTest(filename=filename):
                _, log = self.compile_tex({**files, "B.lean": files["A.lean"]},
                    r"\leanquote[file=" + filename + ",export=required,verify=false]{value}", success=False)
                self.assertIn("current export is required", log)

    def test_allowlist(self):
        files = export_files(axioms="Demo.foo Demo.bar")
        _, log = self.compile_tex(files, r"""
\leanquote[allowaxioms={Demo.foo, Demo.bar},verify=strict]{value}
\leanquote[allowaxioms=Demo.foo]{value}
\leanquote{value}
""", preamble=r"\leanquotesetup{file=A.lean}")
        self.assertEqual(log.count("LEANQUOTE-BADGE:EXTRA AXIOMS"), 2)
        report = log.split("leanquote summary:")[1]
        self.assertIn("allowed Demo.foo Demo.bar", report)
        self.assertIn("EXTRA AXIOMS (Demo.bar)", report)
        self.assertIn("EXTRA AXIOMS (Demo.foo Demo.bar)", report)
        _, log = self.compile_tex(export_files(axioms="sorryAx"),
            r"\leanquote[file=A.lean,allowaxioms=sorryAx,verify=strict]{value}", success=False)
        self.assertIn("Strict verification failed: USES SORRY", log)

    def test_summary_and_single_lines(self):
        data = export().replace("@@module A", "@@module A\n@@lean 4.35.0\n@@commit " + "a"*40)
        snippets, log = self.compile_tex({"A.leanquote": data}, r"""
\leanquote[lines={3,5,6,9}]{}
\leanquote[summary=full]{good,variable.P}
\leanquote[summary=false]{bad}
\leanquote[lines=9,verify=false]{}
""", preamble=r"\leanquotesetup{file=A.leanquote}")
        self.assertEqual(snippets[0].count("-- ..."), 2)
        self.assertEqual(snippets[-1], SOURCE.splitlines()[8])
        report = log.split("leanquote summary:")[1]
        self.assertIn("quotes 3, declarations 4 (2 unique), files 1", report)
        self.assertIn("Lean 4.35.0, commit aaaaaaaa", report)
        self.assertIn("axiom checks passed: 2, unchecked: 1, exempt: 2, warnings: 1", report)
        self.assertIn("Quote 1: Demo.bad -- USES SORRY", report)
        self.assertNotIn("Quote 1: Demo.good", report)
        self.assertIn("Quote 2: Demo.good (5-6) -- axiom check passed", report)
        self.assertIn("Quote 2: variable.P (3) -- context", report)
        _, log = self.compile_tex({"A.lean": SOURCE}, r"\leanquote[file=A.lean,summary=false]{good}")
        self.assertNotIn("leanquote summary:", log)

    def test_context_followed_by_example(self):
        source = "variable (P : Prop) example : False := by sorry\n#check Nat example : False := by sorry\n"
        data = ("@@leanquote-export 4\n@@module A\n@@source A.lean\n@@olean A.olean\n@@trace build-a\n"
                + "".join("@@src " + s + "\n" for s in source.splitlines()))
        files = {"A.lean": source, "A.leanquote": data, "A.olean": "compiled",
                 "A.trace": '{"depHash":"build-a"}'}
        _, log = self.compile_tex(files, r"""
\leanquote[lines=1]{}
\leanquote[lines=2]{}
\leanquote{variable.P}
""", preamble=r"\leanquotesetup{file=A.lean}")
        self.assertEqual(log.count("LEANQUOTE-BADGE:SOURCE ONLY"), 3)
        _, log = self.compile_tex(files, r"\leanquote[file=A.lean,verify=strict,lines=1]{}", success=False)
        self.assertIn("Strict verification failed: SOURCE ONLY", log)

    def test_mixed_metadata_overrides_context_exemption(self):
        data = ("@@leanquote-export 4\n@@module A\n@@source A.lean\n@@olean A.olean\n"
                "@@trace build-a\n@@mixed 1,3\n@@src #check Nat customCommand\n"
                "@@src #check Nat\n@@src variable (P : Prop) customCommand\n")
        _, log = self.compile_tex({"A.leanquote": data}, r"""
\leanquote[lines=1]{}
\leanquote[lines=2]{}
\leanquote{variable.P}
""", preamble=r"\leanquotesetup{file=A.leanquote}")
        self.assertEqual(log.count("LEANQUOTE-BADGE:SOURCE ONLY"), 2)

    def test_bad_statement(self):
        data = export().replace("@@statement theorem good : True", "@@statement theorem good : False")
        _, log = self.compile_tex({"A.leanquote": data},
            r"\leanquote[file=A.leanquote,proof=false]{good}", success=False)
        self.assertIn("statement does not match", log)

    def test_strict_ambiguity(self):
        source = "namespace A\ndef x := 1\nend A\nnamespace B\ndef x := 2\nend B\n"
        _, log = self.compile_tex({"A.lean": source, "A.olean": "compiled"},
            r"\leanquote[file=A.lean,olean=A.olean,verify=strict]{x}", success=False)
        self.assertIn("matches several declarations", log)
        self.assertIn("B.x (A.lean:5)", log)

    def test_unused_allowances(self):
        setup = r"\leanquotesetup{file=A.lean,allowaxioms={Demo.used,Demo.old}}"
        files = export_files(axioms="Demo.used")
        _, log = self.compile_tex(files, r"""
\leanquote[summary=false]{value}
\leanquote[allowaxioms={Demo.used,Demo.local}]{value}
{\leanquotesetup{allowaxioms={Demo.used,Demo.group}}\leanquote{value}}
""", preamble=setup)
        self.assertEqual(log.count("Unused axiom allowance"), 1)
        self.assertIn("Unused axiom allowance 'Demo.old'", log)
        _, log = self.compile_tex(files, r"""
\leanquote[verify=false]{value}
\leanquote[export=never]{value}
\leanquote[allowaxioms={}]{value}
""", preamble=setup)
        self.assertNotIn("Unused axiom allowance", log)
        files["A.trace"] = '{"depHash":"changed"}'
        _, log = self.compile_tex(files, r"\leanquote{value}", preamble=setup)
        self.assertNotIn("Unused axiom allowance", log)

    def test_passage_allowances(self):
        data = export().replace("sorryAx", "Demo.used")
        _, log = self.compile_tex({"A.leanquote": data}, r"""
\leanquote[lines=5-6]{}
\leanquote[lines=9]{}
""", preamble=r"\leanquotesetup{file=A.leanquote,allowaxioms=Demo.used,summary=full}")
        self.assertIn("Demo.bad (9) -- axiom check passed, allowed Demo.used", log)
        self.assertNotIn("Unused axiom allowance", log)

    def test_document_setup_and_import_locations(self):
        source = "import Init\n\nimport Lean\ndef value := 1\n"
        _, log = self.compile_tex(export_files(source), r"""
\leanquotesetup{file=A.lean,allowaxioms=Demo.old,summary=full}
\leanquote[imports]{}
\leanquote{value}
""")
        self.assertIn("imports (1-3) -- context", log)
        self.assertIn("Unused axiom allowance 'Demo.old'", log)

    def test_passage_build_summary(self):
        _, log = self.compile_tex({"A.lean": SOURCE, "A.olean": "compiled"}, r"""
\leanquote{good}
\leanquote[lines=5-6]{}
\leanquote[lines=5-6,verify=false]{}
""", preamble=r"\leanquotesetup{file=A.lean,olean=A.olean,summary=full}")
        self.assertIn("build only: 2, unchecked: 1", log)
        self.assertIn("Demo.good (5-6) -- compiled file current", log)
        self.assertIn("lines 5-6 -- compiled file current", log)

    def test_partial_multiline_string(self):
        source = 'def text : String := "abc\nxyz\ndef"\n'
        data = ("@@leanquote-export 4\n@@module A\n@@source A.lean\n@@olean A.olean\n"
                "@@trace build-a\n@@begin text\n@@range 1 0 3 4\n@@selection 1 4 1 8\n"
                "@@whole\n@@axioms\n@@kind declaration\n"
                + "".join("@@code " + s + "\n" for s in source.splitlines()) + "@@end\n"
                + "".join("@@src " + s + "\n" for s in source.splitlines()))
        files = {**export_files(source), "A.leanquote": data}
        setup = r"\leanquotesetup{file=A.lean,verify=strict,olean=A.olean}"
        self.compile_tex(files, r"\leanquote[lines=1-3]{}", preamble=setup)
        for mode in ["required", "never"]:
            _, log = self.compile_tex(files, r"\leanquote[lines=2,export=" + mode + "]{}",
                                      preamble=setup, success=False)
            self.assertIn("Strict verification failed: SOURCE ONLY", log)

    def test_filters(self):
        for option in ["linerange=2-2", "emptylines=0", "lastline=1"]:
            _, log = self.compile_tex({"A.lean": SOURCE},
                r"\leanquote[file=A.lean," + option + "]{good}", success=False)
            self.assertIn("Incompatible listings option", log)
        for option in ["firstline=2", "linerange=2-2", "emptylines=0", "lastline=1"]:
            with self.subTest(option=option):
                _, log = self.compile_tex({"A.lean": SOURCE},
                    r"\leanquote[file=A.lean,style=clip]{good}", success=False,
                    preamble=r"\lstdefinestyle{clip}{style=leanquote," + option + "}")
                self.assertIn("Incompatible listings option", log)
