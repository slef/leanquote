"""Source positions, links and verification of selected passages."""

from tex_support import TexTestCase

SOURCE = """namespace Demo
-- leanquote-begin: results
variable {P : Prop}
-- leanquote: alias
theorem good : True := by
  trivial

-- Intervening comment.
theorem bad : True := by sorry
-- leanquote-end: results
example : True := by sorry
end Demo
"""


def export():
    data = """@@leanquote-export 4
@@module A
@@source src/A.lean
@@olean A.olean
@@trace build-a
"""
    for name, start, end, axioms in [("good", 5, 6, ""), ("bad", 9, 9, "sorryAx")]:
        lines = SOURCE.splitlines()[start-1:end]
        data += f"""@@begin Demo.{name}
@@range {start} 0 {end} {len(lines[-1])}
@@selection {start} 8 {start} {8 + len(name)}
@@whole
@@axioms {axioms}
@@kind theorem
"""
        data += "".join("@@code " + line + "\n" for line in lines)
        data += f"@@statement theorem {name} : True := ...\n@@end\n"
    return data + "".join("@@src " + line + "\n" for line in SOURCE.splitlines())


class LocationTests(TexTestCase):
    def test_disjoint(self):
        for name, content in [("A.lean", SOURCE), ("A.leanquote", export())]:
            snippets, log = self.compile_tex({name: content}, r"""
\leanquote[lines={5-5, 6-6, 9-9},numbers=left]{}
\leanquote[lines={3-3,5-6,10-10}]{}
""", preamble=r"""
\newcommand\href[2]{\typeout{URL:#1}#2}
\leanquotesetup{sourceurl=https://x/,file=""" + name + "}")
            self.assertEqual(snippets[0].splitlines(), SOURCE.splitlines()[4:6] +
                             ["-- ...", SOURCE.splitlines()[8]])
            self.assertEqual(log.count("URL:https://"), 3)
            self.assertIn("#L9\n", log)
            self.assertNotIn("LEANQUOTE-BADGE:SOURCE ONLY", log)
            self.assertEqual(log.count("LEANQUOTE-BADGE:USES SORRY"), int(name.endswith("quote")))

    def test_references(self):
        for name, content in [("A.lean", SOURCE), ("A.leanquote", export())]:
            snippets, log = self.compile_tex({name: content}, r"""
\leanquoteref{good} \leanquoteref[the result]{Demo.good} \leanquotelineref{bad}
\leanquotesetup{link=false}\leanquoteref{good}
""", preamble=r"""
\newcommand\href[2]{\typeout{URL:#1}#2}
\leanquotesetup{sourceurl=https://x/,file=""" + name + "}")
            self.assertEqual(snippets, [])
            self.assertEqual(log.count("A.lean#L5-L6"), 2)
            self.assertIn("A.lean#L9\n", log)

    def test_provenance(self):
        sha = "a" * 40
        data = export().replace("@@module A", f"""@@module A
@@lean 4.28.0
@@commit {sha}
@@gitpath lib/src/A.lean
@@gitstate clean""")
        _, log = self.compile_tex({"A.leanquote": data, "B.leanquote": data.replace("clean", "dirty")}, r"""
\leanquoteversion\leanquoteref{good}
\leanquote[link=logo]{bad}
\leanquote[link={logo,numbers}]{bad}
\leanquote[file=B.leanquote]{bad}
\leanquote[link=numbers]{bad}
""", preamble=r"""
\newcommand\href[2]{\typeout{URL:#1}#2}
\leanquotesetup{file=A.leanquote,repository=https://x/,numbers=left}
""")
        self.assertEqual(log.replace("\n", "").count(f"URL:https://x/blob/{sha}/lib/src/A.lean#L"), 3)
        self.assertIn("Skipping repository link", log)

    def test_box_link(self):
        _, log = self.compile_tex({"A.lean": SOURCE}, r"""
\leanquote[box,link=box,numbers=left,sourceurl=https://x/]{bad,good}
""", preamble=r"""
\usepackage{hyperref}
\leanquotesetup{file=A.lean}
\tcbset{hyperurl/.append code={\typeout{BOX-URL:#1}}}
""")
        self.assertIn("BOX-URL:https://x/A.lean#L5-L9", log)

    def test_split_box_link(self):
        source = "".join(f"def x{i} := {i}\n" for i in range(1, 81))
        _, log = self.compile_tex({"A.lean": source}, r"""
\leanquote[box,link=box,numbers=left,lines={1-38,42-80}]{}
""", preamble=r"""
\usepackage{hyperref}
\leanquotesetup{file=A.lean,sourceurl=https://x/}
\let\originalhref\href
\renewcommand\href[2]{\typeout{URL:#1}\originalhref{#1}{#2}}
""")
        count = log.count("URL:https://x/A.lean#L1-L80")
        self.assertGreaterEqual(count, 2)
        self.assertEqual(log.count("URL:https://"), count)

    def test_unavailable_metadata_and_conflicting_targets(self):
        _, log = self.compile_tex({"A.lean": SOURCE}, r"""
\leanquoteref{good}\leanquote[numbers=left]{good}
""", preamble=r"\leanquotesetup{file=A.lean,repository=https://x}")
        self.assertIn("Skipping repository link", log)
        for command, message in [
            (r"\leanquoteversion", "Lean version unavailable"),
            (r"\leanquote[link={box,logo}]{good}", "Invalid link targets"),
            (r"\leanquoteref{missing}", "source location"),
        ]:
            with self.subTest(command=command):
                _, log = self.compile_tex({"A.lean": SOURCE}, command, success=False,
                                          preamble=r"\leanquotesetup{file=A.lean}")
                self.assertIn(message, log)

    def test_selections(self):
        for name, content in [("A.lean", SOURCE), ("A.leanquote", export())]:
            with self.subTest(name=name):
                snippets, log = self.compile_tex({name: content}, r"""
\leanquote[line=6]{}
\leanquote[lines=5-9]{}
\leanquote[from=good,to=Demo.bad]{}
\leanquote[proof=false]{good}
""", preamble=r"\leanquotesetup{file=" + name + "}")
                lines = SOURCE.splitlines()
                passage = "\n".join(lines[4:9])
                self.assertEqual(snippets, ["\n".join(lines[4:6]), passage, passage,
                                            "theorem good : True := ..."])
                self.assertEqual(log.count("LEANQUOTE-BADGE:USES SORRY"), 2 if name.endswith("quote") else 0)

    def test_coverage(self):
        snippets, log = self.compile_tex({"A.leanquote": export()}, r"""
\leanquote{alias}
\leanquote[lines=3-6]{}
\leanquote{results}
\leanquote[lines=6-6]{}
\leanquote[lines=11-11]{}
""", preamble=r"\leanquotesetup{file=A.leanquote}")
        self.assertEqual(log.count("LEANQUOTE-BADGE:SOURCE ONLY"), 2)
        self.assertEqual(log.count("LEANQUOTE-BADGE:USES SORRY"), 1)
        self.assertNotIn("leanquote:", snippets[2])

    def test_numbers_and_links(self):
        _, log = self.compile_tex({"A.leanquote": export()}, r"""
\leanquote[numbers=left,numberstyle=\showline,sourceurl=https://example.org/blob/main/]{bad,good}
""", preamble=r"""
\leanquotesetup{file=A.leanquote}
\newcommand\showline[1]{\typeout{ORIGINAL:#1}#1}
\newcommand\href[2]{\typeout{URL:#1}#2}
""")
        self.assertEqual(log.count("URL:https://"), 3)
        for number in [9, 5, 6]:
            self.assertIn(f"URL:https://example.org/blob/main/src/A.lean#L{number}\n", log)
            self.assertIn("ORIGINAL:" + str(number), log)

    def test_links_require_visible_targets(self):
        _, log = self.compile_tex({"A.lean": SOURCE}, r"""
\leanquote{good}
\leanquote[link=false,numbers=right]{good}
\leanquote[numbers=right]{good}
""", preamble=r"""
\leanquotesetup{file=A.lean,sourceurl=https://example.org/}
\newcommand\href[2]{\typeout{URL:#1}#2}
""")
        self.assertEqual(log.count("URL:https://"), 2)
        self.assertIn("URL:https://example.org/A.lean#L5\n", log)
        self.assertIn("URL:https://example.org/A.lean#L6\n", log)

    def test_ambiguous_locations(self):
        source = "namespace A\ndef x := 1\nend A\nnamespace B\ndef x := 2\nend B\n"
        snippets, log = self.compile_tex({"A.lean": source}, r"\leanquote[file=A.lean]{x}")
        self.assertEqual(snippets, ["def x := 1"])
        self.assertIn("A.x (A.lean:2)", log)
        self.assertIn("B.x (A.lean:5)", log)

    def test_imports_fields_and_separators(self):
        source = """-- header
import Init

import Lean
structure X where
  /-- Field doc. -/
  a : Nat
"""
        _, log = self.compile_tex({"A.lean": source}, r"""
\leanquote[file=A.lean,imports,fielddoc=false,numbers=right,numberstyle=\showline]{X}
""", preamble=r"\newcommand\showline[1]{\typeout{ORIGINAL:#1}#1}")
        for number in [2, 4, 5, 7]:
            self.assertIn("ORIGINAL:" + str(number), log)
        self.assertNotIn("ORIGINAL:6", log)

    def test_invalid_selectors(self):
        for arg in ["lines=0-1", "lines=9-5", "lines=1-300", "line=7", "from=good",
                    "from=bad,to=good", "lines=5-6,line=5", "lines={5-6,6-7}", "lines={9-9,5-6}"]:
            with self.subTest(arg=arg):
                _, log = self.compile_tex({"A.leanquote": export()},
                    r"\leanquote[file=A.leanquote," + arg + "]{}", success=False)
                self.assertIn("source location", log)

    def test_partial_and_extra_axioms(self):
        data = export().replace("@@whole\n", "", 1).replace("sorryAx", "Demo.assumed")
        _, log = self.compile_tex({"A.leanquote": data}, r"""
\leanquote{alias}
\leanquote{results}
""", preamble=r"\leanquotesetup{file=A.leanquote}")
        self.assertEqual(log.count("LEANQUOTE-BADGE:SOURCE ONLY"), 1)
        self.assertEqual(log.count("LEANQUOTE-BADGE:EXTRA AXIOMS"), 1)
        self.assertIn("Demo.assumed", log)

    def test_real_hyperref(self):
        _, log = self.compile_tex({"A.lean": SOURCE}, r"""
\leanquote[file=A.lean,sourceurl=https://example.org/blob/main/,numbers=left,box]{good}
""", preamble=r"\usepackage{hyperref}")
        self.assertNotIn("Undefined control sequence", log)

    def test_metadata_and_hidden_doc_numbering(self):
        source = "open Nat in\n/-- doc -/\ntheorem yes : True := by trivial\n"
        _, log = self.compile_tex({"A.lean": source}, r"""
\leanquote[file=A.lean,numbers=left,numberstyle=\showline]{yes}
""", preamble=r"\newcommand\showline[1]{\typeout{ORIGINAL:#1}#1}")
        self.assertIn("ORIGINAL:1", log)
        self.assertNotIn("ORIGINAL:2", log)
        self.assertIn("ORIGINAL:3", log)

    def test_invalid_v4_range(self):
        for data in [export().replace("@@range 5 0 6", "@@range 5 0 2000"),
                     export().replace("@@selection 5 8 5 12\n", ""),
                     export().replace("@@selection 5 8 5 12", "@@selection 5 9 5 8")]:
            _, log = self.compile_tex({"A.leanquote": data},
                r"\leanquote[file=A.leanquote]{good}", success=False)
            self.assertIn("source location", log)
