"""Context commands, explicit selections and export snapshots."""

from export_support import make_export
from tex_support import TexTestCase


class ContextTests(TexTestCase):
    def quotes(self, source, *names):
        return self.compile_tex({"A.lean": source},
            "\n".join(r"\leanquote{" + n + "}" for n in names),
            preamble=r"\leanquotesetup{file=A.lean,verify=false}")

    def test_commands(self):
        var = "variable {P Q : Set Space}\n  (h : P ⊆ Q) [Inhabited Space] [inst : Foo P]"
        commands = ["universe u v", "open scoped BigOperators", "open A.B C",
                    "include h k", "omit x y", 'local infixl:65 " ⊕ " => add',
                    'scoped notation "foo" => 1']
        source = "namespace Demo\n" + "\n".join([var] + commands) + "\nend Demo\n"
        snippets, _ = self.quotes(source, "Demo.variable.P", "variable.Q", "variable.h",
            "variable.Inhabited", "variable.inst", "universe.v", "open.BigOperators",
            "open.A.B", "include.k", "omit.y", "notation.⊕", "notation.foo")
        self.assertEqual(snippets, [var]*5 + commands)

    def test_prefixes(self):
        prefix = "open scoped S in\nomit h in\ninclude k in\nset_option pp.all true in\n"
        code = "theorem t : True := by\n  trivial"
        source = prefix + code + "\ndef x := 0\n"
        snippets, _ = self.quotes(source, "t", "x")
        self.assertEqual(snippets, [prefix + code, "def x := 0"])

    def test_labels(self):
        region = "variable (x : Nat)\n\n#check x"
        source = ("namespace A\n-- leanquote-begin: setup\n" + region +
                  "\n-- leanquote-end: setup\n-- leanquote: demo\nexample : True := by\n"
                  "  trivial\n-- leanquote: inspect\n#check Nat\nend A\n")
        snippets, _ = self.quotes(source, "setup", "A.demo", "inspect", "variable.x")
        self.assertEqual(snippets, [region, "example : True := by\n  trivial",
                                    "#check Nat", "variable (x : Nat)"])

    def test_export(self):
        code = "theorem t : True := by trivial"
        source = "namespace Demo\nvariable {P : Prop}\nomit h in\n" + code + "\nend Demo\n"
        data = make_export(code, name="Demo.t", source=source, version=3,
                           kind="theorem", statement="theorem t : True")
        snippets, log = self.compile_tex({"A.leanquote": data}, r"""
\leanquote[proof=false]{t}
\leanquote{variable.P,t}
\leanquote{t}
""", preamble=r"""
\leanquotesetup{file=A.leanquote}
\ExplSyntaxOn
\cs_new_eq:NN \snapshotindex \__leanquote_index_source:n
\cs_set_protected:Npn \__leanquote_index_source:n #1
  { \typeout{SNAPSHOT-SCAN} \snapshotindex{#1} }
\ExplSyntaxOff
\renewcommand{\leanquotebadgetext}[1]{\typeout{BADGE:#1}}
""")
        self.assertEqual(snippets, ["omit h in\ntheorem t : True",
            "variable {P : Prop}\n\nomit h in\n" + code, "omit h in\n" + code])
        self.assertNotIn("SOURCE ONLY", log)
        self.assertNotIn("Quote includes source snippets", log)
        self.assertEqual(log.count("SNAPSHOT-SCAN"), 1)

    def test_source_only_verification_modes(self):
        source = """-- leanquote: header
import Init
namespace Demo
-- leanquote: params
variable {P : Prop}
open Nat
universe u
include P
omit P
local notation "foo" => True
instance : Inhabited Nat := ⟨0⟩
end Demo
"""
        context = "header,Demo.variable.P,params,open.Nat,universe.u,include.P,omit.P,notation.foo"
        _, log = self.compile_tex({"A.lean": source}, r"""
\leanquote{variable.P}
\leanquote{instance.Inhabited}
""", preamble=r"\leanquotesetup{file=A.lean}")
        self.assertNotIn("LEANQUOTE-BADGE:", log)
        self.assertNotIn("Quote includes source snippets", log)

        for files, setup in [
            ({"A.lean": source, "A.olean": "compiled"}, "file=A.lean,olean=A.olean,verify=true"),
            ({"A.leanquote": make_export("def value := 1", source=source)}, "file=A.leanquote"),
        ]:
            with self.subTest(setup=setup):
                _, log = self.compile_tex(files, r"\leanquote{" + context + "}" + r"""
\leanquote[verify=false]{instance.Inhabited}
\typeout{EXPECT-SOURCE-MARK}
\leanquote{instance.Inhabited,variable.P}
""", preamble=r"\leanquotesetup{" + setup + "}")
                before, after = log.split("EXPECT-SOURCE-MARK")
                self.assertNotIn("LEANQUOTE-BADGE:", before)
                self.assertNotIn("Quote includes source snippets", before)
                self.assertEqual(after.count("LEANQUOTE-BADGE:SOURCE ONLY"), 1)
                self.assertIn("Quote includes source snippets", after)

    def test_diagnostic_and_region_badges(self):
        diagnostics = ["#check Nat", "#print Nat", "#reduce 1 + 1", "#eval 1 + 1"]
        setup = ("open Nat\n-- def ignored := 1\n\n/- nested /- comment -/\n"
                 "theorem ignored : True := by sorry\n-/\nvariable {P : Prop}\n"
                 "  (h : P)\ninclude h\n" + "\n".join(diagnostics))
        source = "".join(f"-- leanquote: d{i}\n{code}\n" for i, code in enumerate(diagnostics))
        substantive = ["example : True := by sorry", "def x := 1", "theorem t : True := by trivial",
                       "instance : Inhabited Nat := ⟨0⟩", "#check_custom Nat",
                       "open Nat in example : True := by sorry"]
        regions = {"setup": setup}
        for i, cmd in enumerate(substantive):
            regions[f"r{i}"] = f"open Nat\n{cmd}\n#check Nat"
        regions["last"] = "open Nat"
        for name, code in regions.items():
            source += f"-- leanquote-begin: {name}\n{code}\n-- leanquote-end: {name}\n"
        body = r"""
\leanquote{d0,d1,d2,d3}
\leanquote{setup}
\leanquote{last}
\typeout{EXPECT-REGION-MARKS}
""" + "".join(f"\\leanquote{{r{i}}}\n" for i in range(len(substantive)))
        for files, options in [
            ({"A.lean": source, "A.olean": "compiled"}, "file=A.lean,olean=A.olean,verify=true"),
            ({"A.leanquote": make_export("def x := 1", name="x", source=source)}, "file=A.leanquote"),
        ]:
            with self.subTest(options=options):
                snippets, log = self.compile_tex(files, body, preamble=r"\leanquotesetup{" + options + "}")
                self.assertEqual(snippets[:3], ["\n\n".join(diagnostics), setup, "open Nat"])
                before, after = log.split("EXPECT-REGION-MARKS")
                self.assertNotIn("LEANQUOTE-BADGE:", before)
                self.assertNotIn("Quote includes source snippets", before)
                self.assertEqual(after.count("LEANQUOTE-BADGE:SOURCE ONLY"), len(substantive))

    def test_multiline_and_duplicate_targets(self):
        items = ["variable\n  [C Nat] [C Bool]", "instance {P : Prop} :\n  C P where\n  x := P",
                 'local notation\n  "𝓟" => P', 'prefix:70 "!" =>\n  Not',
                 'postfix:80 "?" => f', 'infixr:50 " ++ " => append']
        snippets, log = self.quotes("\n".join(items), "variable.C", "instance.C",
                                    "notation.𝓟", "notation.!", "notation.?", "notation.++")
        self.assertEqual(snippets, items)
        self.assertNotIn("matches several", log)

    def test_priority_and_ambiguity(self):
        source = """namespace A
variable (x : Nat)
end A
namespace B
variable (x : Bool)
end B
-- leanquote: value
#check Nat
def value := 0
"""
        snippets, log = self.quotes(source, "variable.x", "B.variable.x", "value")
        self.assertEqual(snippets, ["variable (x : Nat)", "variable (x : Bool)", "def value := 0"])
        self.assertIn("matches several", log)

    def test_invalid_marker(self):
        _, log = self.compile_tex({"A.lean": "-- leanquote-begin: one\n-- leanquote-end: two\n"},
            r"\leanquote[file=A.lean,verify=false]{one}", success=False)
        self.assertIn("unmatched", log)

    def test_snapshot_labels_and_warning_priority(self):
        code = "theorem t : True := by sorry"
        source = "-- leanquote: demo\n#check True\n" + code + "\ndef hidden := 0\n"
        data = make_export(code, source=source, name="t", axioms="sorryAx")
        snippets, log = self.compile_tex({"A.leanquote": data}, r"""
\leanquote{demo,t}
""", preamble=r"""
\leanquotesetup{file=A.leanquote}
\renewcommand{\leanquotebadgetext}[1]{\typeout{BADGE:#1}}
""")
        self.assertEqual(snippets, ["#check True\n\n" + code])
        self.assertIn("BADGE:USES SORRY", log)
        _, log = self.compile_tex({"A.leanquote": data},
            r"\leanquote[file=A.leanquote]{hidden}", success=False)
        self.assertIn("not found", log)

    def test_stale_export_region(self):
        source = "-- leanquote-begin: setup\nopen A\n-- leanquote-end: setup\n"
        data = make_export("def value := 1", source=source)
        snippets, log = self.compile_tex({"A.leanquote": data, "A.lean": source.replace("open A", "open B")},
            r"\leanquote[file=A.leanquote]{setup}",
            preamble=r"\renewcommand{\leanquotebadgetext}[1]{\typeout{BADGE:#1}}")
        self.assertEqual(snippets, ["open A"])
        self.assertIn("BADGE:UNVERIFIED", log)

    def test_markers_respect_lexer_and_docs(self):
        source = """-- leanquote: header
import Init
/-
-- leanquote-begin: fake
-/
def s := "text
-- leanquote-end: fake
more"
-- leanquote: inspect
/-- Example. -/
@[simp]
theorem answer : True := by trivial
"""
        snippets, _ = self.compile_tex({"A.lean": source}, r"""
\leanquote{header}
\leanquote[doc]{inspect}
\leanquote[proof=false]{inspect}
""", preamble=r"\leanquotesetup{file=A.lean,verify=false}")
        self.assertEqual(snippets, ["import Init", "/-- Example. -/\n@[simp]\ntheorem answer : True := by trivial",
                                    "@[simp]\ntheorem answer : True := ..."])
