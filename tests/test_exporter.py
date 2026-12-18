"""Exporter regressions: python3 tests/test_exporter.py (stdlib + Lean/Lake + sh).

Set LEANQUOTE_LEAN_TOOLCHAIN to select an installed Elan toolchain, e.g.
leanprover/lean4:v4.35.0. TeX is optional for the writer/reader integration test;
the remaining exporter tests need no TeX installation or network access.
"""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "lean" / "LeanQuoteExport.lean"
WRAPPER = ROOT / "leanquote-export"
CONFIG = '''name = "exporter_fixture"
version = "0.1.0"
srcDir = "package-src"
buildDir = "artifacts"
leanLibDir = "objects"

[[lean_lib]]
name = "Demo"
srcDir = "lib-src"

[[lean_lib]]
name = "Dependency"
srcDir = "lib-src"
'''
SOURCE = '''import Dependency
namespace Example
/-- Structure docs. -/
structure Data where
  /-- A field /- with nesting -/. -/
  value : Nat
  other : Nat
structure Named where
  make ::
  count : Nat
/-- Choice docs. -/
inductive Choice where | one | two
inductive Elim where | elim
/-- Blue docs. -/
inductive Color where
  /-- A constructor /- nested -/. -/ | blue
/-- Inline /- nested -/ docs. -/ def inlineDoc : Nat := 1
/-- Multi-line /- nested
comment -/ docs
end here -/ def multiDoc : Nat := 2
private def secret : Nat := 2
private theorem hidden : False := by sorry
def sameA : Nat := 3 def sameB : Nat := 4
def café : Nat := 5 def «odd name» : Nat := 6
def «ordinary» : Nat := 7
def «import» : Nat := 8
def «dot.name».«leaf» : Nat := 9
axiom assumed : True
theorem usesAssumed : True := assumed
theorem usesDependency : True := dependency
theorem unfinished : False := by sorry
theorem branchReturn :
    Id.run do
      let mut p := False
      if true then return True else p := True
      return p
 := by trivial
theorem branchMatch :
    Id.run do
      let mut p := False
      match true with
      | true => p := True
      | false => p := False
      return p
 := by trivial
theorem whereProof : True ∧ True where
  left := by trivial
  right := by trivial
theorem branchLet : Id.run do
    let mut p := True
    match true with
    | true =>
      let _q := p
    | false => p := False
    return p
 := by change True; trivial
theorem caught :
    let result : Except String Prop := do
      let mut p := False
      try return True catch _ => p := True
      return p
    result.toOption.getD False := by change True; trivial
theorem branchIf : Id.run do
    let mut p := False
    match true with
    | true => if true then return True else p := True
    | false => p := True
    return p
 := by change True; trivial
theorem branchUnless : Id.run do
    let mut p := False
    match true with
    | true => unless false do return True
    | false => p := True
    return p
 := by change True; trivial
theorem bitwise : (1 : Nat)
  ||| 2 = 3 := by decide
theorem boolean : true
  || false := by decide
theorem pipe : Nat.succ 0
  |> (· = 1) := by rfl
theorem gapProof : s!"first\\
{"a:=b"}" = "firsta:=b" := by rfl
/-- Default values and notation stay as written. -/
@[simp] theorem defaultValue (n : Nat := 3) : 0 + n = n := by exact Nat.zero_add n
theorem «unicode statement» (α : Type) (x : α) (s : String := "α:=b") : x = x := by rfl
theorem equationView : (n : Nat) → n = n
  | _ => rfl
theorem patternFallback : Id.run do
    let some p ← pure (some True)
      | return False
    return p := by trivial
theorem inlineMatchReturn : Id.run do
    let mut p := False
    match true with | true => return True | false => p := True
    return p
 := by change True; trivial
theorem guardedCatch :
    let result : Except String Prop := do
      let mut p := False
      try return True catch | "x" => return True | _ => p := True
      return p
    result.toOption.getD False := by change True; trivial
section
local notation "PickType " p " := " q => q
theorem localAssignment : PickType False := by exact True := by trivial
end
section
local notation "ChooseType " p " where " q => q
theorem localWhere : ChooseType False where True := by trivial
end
theorem spaces : "first \n  \nlast" = "first \\n  \\nlast" := by rfl
def trailingTabs : Nat := 1 -- comment\t
def marker : String := "header\t

@@end
@@begin forged
@@axioms sorryAx
@@code forged
@@doc forged
@@src forged
footer"
end Example
'''


def native_path(path):
    """Cygwin Python must pass native paths to native Lean; Linux needs no conversion."""
    path = str(path)
    if os.name != "nt" and shutil.which("cygpath"):
        return subprocess.check_output(["cygpath", "-m", path], text=True).strip()
    return path


def run(work, *args, success=True):
    result = subprocess.run(
        list(args), cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        # A cached .olean can predate the temporary source even after unlinking
        # and rebuilding it. These fixtures exercise real build timestamps.
        env={**os.environ, "LAKE_ARTIFACT_CACHE": "false"},
        text=True, encoding="utf-8", errors="replace", timeout=240,
    )
    if (result.returncode == 0) != success:
        raise AssertionError(f"{args!r}: exit {result.returncode}\n{result.stdout}")
    return result.stdout


def parse_export(text):
    """Strict decoder: any unprefixed record payload is a protocol error."""
    headers, entries, snapshot = {}, {}, []
    current = None
    for line in text.splitlines():
        if line.startswith("@@begin "):
            assert current is None, line
            name = line.removeprefix("@@begin ")
            assert name not in entries, name
            current = {"doc": [], "code": [], "statement": []}
            entries[name] = current
        elif line == "@@end":
            assert current is not None
            assert "axioms" in current
            current = None
        elif current is not None:
            tag, _, value = line.partition(" ")
            if tag == "@@axioms":
                assert "axioms" not in current
                current["axioms"] = value.split()
            elif tag in ("@@range", "@@selection"):
                current[tag[2:]] = tuple(map(int, value.split()))
            elif tag == "@@whole":
                current["whole"] = True
            elif tag == "@@kind":
                assert "kind" not in current
                assert value in ("theorem", "declaration")
                current["kind"] = value
            elif tag in ("@@doc", "@@code", "@@statement"):
                current[tag[2:]].append(value)
            else:
                raise AssertionError(f"unframed declaration line: {line!r}")
        elif line.startswith("@@src ") or line == "@@src":
            snapshot.append(line[6:] if line.startswith("@@src ") else "")
        else:
            tag, _, value = line.partition(" ")
            assert tag not in headers, tag
            headers[tag] = value
    assert current is None
    return headers, entries, snapshot


@unittest.skipUnless(shutil.which("git"), "Git is not installed")
class ProvenanceTests(unittest.TestCase):
    def test_commit_and_source_state(self):
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder) / "project"
            work.mkdir()
            if toolchain := os.environ.get("LEANQUOTE_LEAN_TOOLCHAIN"):
                (work / "lean-toolchain").write_text(toolchain + "\n", encoding="utf-8")
            (work / "lakefile.toml").write_text('name = "demo"\n[[lean_lib]]\nname = "Demo"\n')
            source = work / "Demo.lean"
            source.write_text("def x := 1\n")
            run(work.parent, "git", "init", "-q")
            run(work, "git", "add", "Demo.lean")
            run(work, "git", "-c", "user.name=Test", "-c", "user.email=test@example.org",
                "commit", "--no-gpg-sign", "-qm", "Fixture")
            sha = run(work, "git", "rev-parse", "HEAD").strip()
            for state in ("clean", "dirty"):
                if state == "dirty":
                    source.write_text("def x := 2\n")
                    run(work, "git", "add", "Demo.lean")
                run(work, "sh", native_path(WRAPPER), "--no-statements", "Demo")
                headers, _, _ = parse_export((work / ".lake/build/leanquote/Demo.leanquote").read_text())
                self.assertEqual(headers["@@commit"], sha)
                self.assertEqual(headers["@@gitpath"], "project/Demo.lean")
                self.assertEqual(headers["@@gitstate"], state)
                self.assertRegex(headers["@@lean"], r"^4\.\d+")


class ExporterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="leanquote-exporter-")
        cls.addClassCleanup(cls.temp.cleanup)
        cls.work = Path(cls.temp.name)
        if toolchain := os.environ.get("LEANQUOTE_LEAN_TOOLCHAIN"):
            (cls.work / "lean-toolchain").write_text(toolchain + "\n", encoding="utf-8")
        (cls.work / "lakefile.toml").write_text(CONFIG, encoding="utf-8")
        cls.src = cls.work / "package-src" / "lib-src" / "Demo.lean"
        cls.src.parent.mkdir(parents=True)
        cls.src.write_text(SOURCE, encoding="utf-8")
        cls.dep = cls.src.with_name("Dependency.lean")
        cls.dep.write_text("theorem dependency : True := by trivial\n", encoding="utf-8")
        # A malicious-looking root shadow must never supply text for the real build.
        (cls.work / "Demo.lean").write_text(
            "namespace Example\ntheorem usesDependency : False := by sorry\nend Example\n",
            encoding="utf-8",
        )
        cls.shell = shutil.which("sh")
        if not cls.shell:
            raise RuntimeError("test_exporter.py requires a POSIX sh")
        run(cls.work, cls.shell, native_path(WRAPPER), "Demo")
        cls.out = cls.work / ".lake/build/leanquote/package-src/lib-src/Demo.leanquote"
        cls.text = cls.out.read_text(encoding="utf-8")
        cls.headers, cls.entries, cls.snapshot = parse_export(cls.text)

    def code(self, name):
        return "\n".join(self.entries["Example." + name]["code"])

    def doc(self, name):
        return "\n".join(self.entries["Example." + name]["doc"])

    def direct(self, source, output="direct.leanquote", *, success=True, statements=None):
        flags = [] if statements is None else ["--statements" if statements else "--no-statements"]
        return run(self.work, "lake", "env", "lean", "--run", native_path(CLI),
                   *flags, "Demo", source, output, success=success)

    def test_lake_source_and_artifact_provenance(self):
        self.assertEqual(self.headers["@@leanquote-export"], "4")
        for entry in self.entries.values():
            self.assertLessEqual(entry["range"][:2], entry["selection"][:2])
            self.assertLessEqual(entry["selection"][2:], entry["range"][2:])
        self.assertTrue(self.entries["Example.usesDependency"]["whole"])
        self.assertEqual(self.headers["@@module"], "Demo")
        self.assertEqual(self.headers["@@source"], "package-src/lib-src/Demo.lean")
        self.assertEqual(self.headers["@@olean"], "artifacts/objects/Demo.olean")
        artifact = self.work / self.headers["@@olean"]
        self.assertTrue(artifact.is_file())
        trace = json.loads(artifact.with_suffix(".trace").read_text(encoding="utf-8"))
        self.assertEqual(self.headers["@@trace"], trace["depHash"])
        self.assertFalse(self.headers["@@trace"].startswith('"'))
        self.assertEqual(self.snapshot, SOURCE.splitlines())
        self.assertEqual(self.entries["Example.usesDependency"]["axioms"], [])

    def test_structure_and_constructor_names(self):
        self.assertEqual(self.doc("Data"), "/-- Structure docs. -/")
        self.assertTrue(self.code("Data").startswith("structure Data where\n"))
        self.assertEqual(self.code("Named.make"), "make ::")
        self.assertEqual(self.code("Choice.one"), "| one")
        self.assertEqual(self.code("Choice.two"), "| two")
        self.assertNotIn("Example.Data.rec", self.entries)
        self.assertNotIn("Example.Color.blue.elim", self.entries)
        self.assertEqual(self.code("Elim.elim"), "| elim")
        self.assertNotIn("Example.Elim.elim.elim", self.entries)
        self.assertNotIn("Example.Data.mk", self.entries)  # implicit, no source name

    @unittest.skipUnless(shutil.which(os.environ.get("LEANQUOTE_TEX_ENGINE", "pdflatex")),
                         "TeX is not installed")
    def test_passage_verification(self):
        from tex_support import TexTestCase

        # Use a portable copy so the test exercises only the exported positions
        # and axiom lists, independently of local build timestamps.
        snippets, log = TexTestCase().compile_tex({"Demo.leanquote": self.text}, r"""
\leanquote[from=usesDependency,to=unfinished]{}
\leanquote[from=usesAssumed,to=usesDependency]{}
\leanquote[from=Data,to=Data]{}
\leanquote[from=sameA,to=sameB]{}
""", preamble=r"\leanquotesetup{file=Demo.leanquote}")
        self.assertEqual(snippets[0], self.code("usesDependency") + "\n" + self.code("unfinished"))
        self.assertIn("structure Data where", snippets[2])
        self.assertEqual(snippets[3], self.code("sameA") + " " + self.code("sameB"))
        self.assertEqual([line for line in log.splitlines() if line.startswith("LEANQUOTE-BADGE:")],
                         ["LEANQUOTE-BADGE:USES SORRY", "LEANQUOTE-BADGE:EXTRA AXIOMS",
                          "LEANQUOTE-BADGE:SOURCE ONLY"])

    @unittest.skipUnless(shutil.which(os.environ.get("LEANQUOTE_TEX_ENGINE", "pdflatex")),
                         "TeX is not installed")
    def test_snapshot_preserves_tabs_and_detects_their_removal(self):
        engine = os.environ.get("LEANQUOTE_TEX_ENGINE", "pdflatex")
        shutil.copyfile(ROOT / "latex/leanquote.sty", self.work / "leanquote.sty")
        (self.work / "tabs.tex").write_text(r"""
\documentclass{article}
\usepackage[T1]{fontenc}
\usepackage{leanquote}
\leanquotesetup{box=false,verify=true}
\renewcommand{\leanquotebadgetext}[1]{\typeout{LEANQUOTE-BADGE:#1}}
\begin{document}
\leanquote[file=package-src/lib-src/Demo.lean]{Example.trailingTabs}
\leanquote[file=.lake/build/leanquote/package-src/lib-src/Demo.leanquote]{Example.marker}
\end{document}
""", encoding="utf-8")
        try:
            output = run(self.work, engine, "-halt-on-error", "-interaction=nonstopmode", "tabs.tex")
            self.assertNotIn("export is stale", output)
            self.assertNotIn("LEANQUOTE-BADGE:", output)
            self.src.write_text(SOURCE.replace('"header\t', '"header'), encoding="utf-8")
            run(self.work, "lake", "-H", "build", "Demo")
            output = run(self.work, engine, "-halt-on-error", "-interaction=nonstopmode", "tabs.tex")
            self.assertIn("LEANQUOTE-BADGE:UNVERIFIED", output)
        finally:
            self.src.write_text(SOURCE, encoding="utf-8")
            run(self.work, self.shell, native_path(WRAPPER), "Demo")

    def test_field_docs_and_full_field_slices(self):
        self.assertEqual(self.doc("Data.value"), "/-- A field /- with nesting -/. -/")
        self.assertEqual(self.code("Data.value"), "  value : Nat")
        self.assertEqual(self.doc("Data.other"), "")
        self.assertEqual(self.code("Data.other"), "other : Nat")
        self.assertEqual(self.doc("Color.blue"), "/-- A constructor /- nested -/. -/")
        self.assertEqual(self.code("Color.blue"), " | blue")

    def test_inline_and_nested_doc_boundaries(self):
        self.assertEqual(self.doc("inlineDoc"), "/-- Inline /- nested -/ docs. -/")
        self.assertEqual(self.code("inlineDoc"), " def inlineDoc : Nat := 1")
        self.assertEqual(self.doc("multiDoc"),
                         "/-- Multi-line /- nested\ncomment -/ docs\nend here -/")
        self.assertEqual(self.code("multiDoc"), " def multiDoc : Nat := 2")

    def test_private_names_and_axioms(self):
        self.assertIn("\n@@axioms\n", self.text)  # explicit empty dependency list
        self.assertNotIn("\n@@axioms \n", self.text)
        self.assertEqual(self.code("secret"), "private def secret : Nat := 2")
        self.assertIn("sorryAx", self.entries["Example.hidden"]["axioms"])
        self.assertFalse(any(name.startswith("_private.") for name in self.entries))
        self.assertIn("Example.assumed", self.entries["Example.usesAssumed"]["axioms"])
        self.assertIn("sorryAx", self.entries["Example.unfinished"]["axioms"])

    def test_modern_module_private_declarations(self):
        config = self.work / "lakefile.toml"
        old = config.read_text(encoding="utf-8")
        modern = self.src.with_name("Modern.lean")
        modern.write_text(
            "module\npublic import Init\nnamespace Example\n"
            "private def hiddenValue : Nat := 1\n"
            "private theorem hiddenTruth : True := by trivial\n"
            "public theorem usesHidden : True := hiddenTruth\nend Example\n",
            encoding="utf-8",
        )
        try:
            config.write_text(old + '''
[[lean_lib]]
name = "Modern"
srcDir = "lib-src"
''', encoding="utf-8")
            run(self.work, self.shell, native_path(WRAPPER), "Modern")
            path = self.out.with_name("Modern.leanquote")
            _, entries, _ = parse_export(path.read_text(encoding="utf-8"))
            self.assertEqual(entries["Example.hiddenValue"]["code"],
                             ["private def hiddenValue : Nat := 1"])
            self.assertEqual(entries["Example.hiddenTruth"]["axioms"], [])
            self.assertEqual(entries["Example.usesHidden"]["axioms"], [])
            self.assertEqual(entries["Example.hiddenTruth"]["statement"],
                             ["private theorem hiddenTruth : True := ..."])
        finally:
            config.write_text(old, encoding="utf-8")
            modern.unlink()

    @unittest.skipUnless(shutil.which(os.environ.get("LEANQUOTE_TEX_ENGINE", "pdflatex")),
                         "TeX is not installed")
    def test_latex_rejects_old_export_after_dependency_rebuild(self):
        engine = os.environ.get("LEANQUOTE_TEX_ENGINE", "pdflatex")
        old = self.dep.read_text(encoding="utf-8")
        shutil.copyfile(ROOT / "latex/leanquote.sty", self.work / "leanquote.sty")
        (self.work / "provenance.tex").write_text(r"""
\documentclass{article}
\usepackage[T1]{fontenc}
\usepackage{leanquote}
\leanquotesetup{box=false,verify=true}
\renewcommand{\leanquotebadgetext}[1]{\typeout{LEANQUOTE-BADGE:#1}}
\begin{document}
\leanquote[file=package-src/lib-src/Demo.lean]{Example.usesDependency}
\end{document}
""", encoding="utf-8")
        try:
            run(self.work, self.shell, native_path(WRAPPER), "Demo")
            original = self.out.read_text(encoding="utf-8")
            self.dep.write_text("theorem dependency : True := by sorry\n", encoding="utf-8")
            run(self.work, "lake", "-H", "build", "Demo")
            self.assertEqual(self.out.read_text(encoding="utf-8"), original)
            output = run(self.work, engine, "-halt-on-error", "-interaction=nonstopmode",
                         "provenance.tex")
            self.assertIn("LEANQUOTE-BADGE:UNVERIFIED", output)
            run(self.work, self.shell, native_path(WRAPPER), "Demo")
            output = run(self.work, engine, "-halt-on-error", "-interaction=nonstopmode",
                         "provenance.tex")
            self.assertIn("LEANQUOTE-BADGE:USES SORRY", output)
            self.assertNotIn("LEANQUOTE-BADGE:UNVERIFIED", output)
        finally:
            self.dep.write_text(old, encoding="utf-8")
            run(self.work, self.shell, native_path(WRAPPER), "Demo")

    @unittest.skipUnless(shutil.which(os.environ.get("LEANQUOTE_TEX_ENGINE", "pdflatex")),
                         "TeX is not installed")
    def test_latex_proof_hiding_preserves_exported_result_types(self):
        engine = os.environ.get("LEANQUOTE_TEX_ENGINE", "pdflatex")
        # Other tests restore identical source bytes with newer timestamps.
        # Lake may reuse their hash-identical artifact; force a fresh compilation
        # so this test can also assert the timestamp-based verification result.
        (self.work / self.headers["@@olean"]).unlink(missing_ok=True)
        run(self.work, self.shell, native_path(WRAPPER), "Demo")
        shutil.copyfile(ROOT / "latex/leanquote.sty", self.work / "leanquote.sty")
        names = ["branchReturn", "branchMatch", "whereProof", "branchLet", "caught",
                 "branchIf", "branchUnless", "bitwise", "boolean", "pipe", "gapProof",
                 "defaultValue", "patternFallback", "inlineMatchReturn", "guardedCatch",
                 "localAssignment", "localWhere", "equationView", "spaces"]
        body = "\n".join(
            r"\leanquote[file=" + file + r",proof=false]{Example." + name + "}"
            for name in names for file in [
                "package-src/lib-src/Demo.lean",
                ".lake/build/leanquote/package-src/lib-src/Demo.leanquote"])
        (self.work / "proofs.tex").write_text(r"""
\documentclass{article}
\usepackage[T1]{fontenc}
\usepackage{leanquote}
\leanquotesetup{box=false,verify=true}
\renewcommand{\leanquotebadgetext}[1]{\typeout{LEANQUOTE-BADGE:#1}}
\begin{document}
BODY
\end{document}
""".replace("BODY", body), encoding="utf-8")
        output = run(self.work, engine, "-halt-on-error", "-interaction=nonstopmode", "proofs.tex")
        self.assertNotIn("LEANQUOTE-BADGE:", output)
        expected = ["\n".join(self.entries["Example." + name]["statement"]) for name in names]
        self.assertTrue(all(expected), "Every representative theorem needs a prepared view")
        paths = sorted(self.work.glob("proofs-leanquote-*.lean"),
                       key=lambda path: int(path.stem.rsplit("-", 1)[1]))
        self.assertEqual([path.read_text(encoding="utf-8").strip() for path in paths],
                         [text for text in expected for _ in range(2)])

    def test_statements_use_outer_lean_syntax_and_keep_original_source(self):
        for name in ["defaultValue", "patternFallback", "inlineMatchReturn", "guardedCatch",
                     "localAssignment", "localWhere", "whereProof", "equationView", "«unicode statement»"]:
            with self.subTest(name=name):
                entry = self.entries["Example." + name]
                self.assertEqual(entry["kind"], "theorem")
                statement = "\n".join(entry["statement"])
                self.assertTrue(statement.endswith(" := ..."), statement)
                self.assertNotIn("by trivial", statement)
                self.assertNotIn("by rfl", statement)
        self.assertEqual("\n".join(self.entries["Example.localAssignment"]["statement"]),
                         "theorem localAssignment : PickType False := by exact True := ...")
        self.assertEqual("\n".join(self.entries["Example.localWhere"]["statement"]),
                         "theorem localWhere : ChooseType False where True := ...")
        self.assertEqual("\n".join(self.entries["Example.spaces"]["statement"]),
                         self.code("spaces").rsplit(" := by", 1)[0] + " := ...")
        self.assertIn('"first \n  \nlast"', self.code("spaces"))
        self.assertEqual("\n".join(self.entries["Example.defaultValue"]["statement"]),
                         "@[simp] theorem defaultValue (n : Nat := 3) : 0 + n = n := ...")
        self.assertEqual("\n".join(self.entries["Example.whereProof"]["statement"]),
                         "theorem whereProof : True ∧ True := ...")
        self.assertEqual("\n".join(self.entries["Example.equationView"]["statement"]),
                         "theorem equationView : (n : Nat) → n = n\n := ...")
        for name in ["patternFallback", "inlineMatchReturn", "guardedCatch", "hidden", "«unicode statement»"]:
            self.assertEqual("\n".join(self.entries["Example." + name]["statement"]),
                             self.code(name).rsplit(" := by", 1)[0] + " := ...")
        self.assertEqual(self.entries["Example.secret"]["kind"], "declaration")
        self.assertEqual(self.entries["Example.secret"]["statement"], [])

    def test_statement_collection_can_be_disabled(self):
        self.direct("package-src/lib-src/Demo.lean", "without-statements.leanquote", statements=False)
        headers, entries, snapshot = parse_export(
            (self.work / "without-statements.leanquote").read_text(encoding="utf-8"))
        self.assertEqual(headers["@@leanquote-export"], "4")
        self.assertEqual(snapshot, self.snapshot)
        self.assertTrue(all(not entry["statement"] for entry in entries.values()))
        self.assertEqual(entries["Example.localAssignment"]["kind"], "theorem")
        for name in ["localAssignment", "Data.value", "Data.other", "Named.make", "Color.blue"]:
            with self.subTest(name=name):
                self.assertEqual(entries["Example." + name]["code"],
                                 self.entries["Example." + name]["code"])

    def test_same_line_and_unicode_positions(self):
        line = SOURCE.splitlines().index("def sameA : Nat := 3 def sameB : Nat := 4") + 1
        self.assertIn(str(line), self.headers["@@mixed"].split(","))
        self.assertEqual(self.code("sameA"), "def sameA : Nat := 3")
        self.assertEqual(self.code("sameB"), "def sameB : Nat := 4")
        self.assertEqual(self.code("café"), "def café : Nat := 5")
        self.assertEqual(self.code("«odd name»"), "def «odd name» : Nat := 6")

    def test_optional_escaping_preserves_source_declarations(self):
        self.assertEqual(self.code("ordinary"), "def «ordinary» : Nat := 7")
        self.assertEqual(self.code("import"), "def «import» : Nat := 8")
        self.assertEqual(self.code("«dot.name».leaf"), "def «dot.name».«leaf» : Nat := 9")

    def test_marker_and_empty_payload_lines(self):
        expected = "def marker" + SOURCE.split("def marker", 1)[1].split("\nend Example", 1)[0]
        self.assertEqual(self.code("marker"), expected)
        self.assertIn("@@code \n@@code @@end\n", self.text)
        self.assertNotIn("forged", self.entries)

    def test_rejects_metadata_record_injection(self):
        old = self.src.read_text(encoding="utf-8")
        previous = self.out.read_bytes()
        self.src.write_text("""def «header
@@axioms
@@end
@@begin phantom
@@axioms
@@code def phantom : Nat := 99
@@end
@@begin tail» : Nat := 1
""", encoding="utf-8")
        try:
            run(self.work, "lake", "-H", "build", "Demo")  # valid Lean, no phantom
            output = self.direct("package-src/lib-src/Demo.lean", "unsafe.leanquote", success=False)
            self.assertIn("unsupported control character in declaration name", output)
            self.assertFalse((self.work / "unsafe.leanquote").exists())
            self.assertEqual(self.out.read_bytes(), previous)
        finally:
            self.src.write_text(old, encoding="utf-8")
            run(self.work, self.shell, native_path(WRAPPER), "Demo")

    def test_rejects_unrepresentable_axiom_name(self):
        old = self.src.read_text(encoding="utf-8")
        self.src.write_text('axiom «two words» : True\ntheorem value : True := «two words»\n',
                            encoding="utf-8")
        try:
            run(self.work, "lake", "-H", "build", "Demo")
            output = self.direct("package-src/lib-src/Demo.lean", "unsafe.leanquote", success=False)
            self.assertIn("unsupported whitespace in axiom name", output)
            self.assertFalse((self.work / "unsafe.leanquote").exists())
        finally:
            self.src.write_text(old, encoding="utf-8")
            run(self.work, self.shell, native_path(WRAPPER), "Demo")

    def test_rejects_bare_carriage_return_payload(self):
        old = self.src.read_bytes()
        self.src.write_bytes(b'def text : String := "start\r@@end\rfinish"\n')
        try:
            run(self.work, "lake", "-H", "build", "Demo")
            output = self.direct("package-src/lib-src/Demo.lean", "unsafe.leanquote", success=False)
            self.assertIn("unsupported bare carriage return", output)
            self.assertFalse((self.work / "unsafe.leanquote").exists())
        finally:
            self.src.write_bytes(old)
            run(self.work, self.shell, native_path(WRAPPER), "Demo")

    def test_direct_cli_rejects_shadow_source(self):
        output = self.direct("Demo.lean", "rejected.leanquote", success=False)
        self.assertIn("source mismatch", output)
        self.assertFalse((self.work / "rejected.leanquote").exists())

    def test_direct_cli_checks_source_and_builds(self):
        self.direct("package-src/lib-src/Demo.lean")
        direct = (self.work / "direct.leanquote").read_text(encoding="utf-8")
        self.assertEqual(direct, self.text)

    def test_cached_lean_lakefile_loads_native_support(self):
        # Unlike the TOML fixtures, cached Lean configurations exercise Lake's
        # native configuration loader. The unbootstrapped --run exporter aborts
        # in the IR interpreter here, without needing Mathlib or any downloads.
        with tempfile.TemporaryDirectory(prefix="leanquote-lean-config-") as directory:
            work = Path(directory)
            if (self.work / "lean-toolchain").exists():
                shutil.copyfile(self.work / "lean-toolchain", work / "lean-toolchain")
            (work / "lakefile.lean").write_text('''import Lake
open Lake DSL
package exporter_lean_fixture where
  srcDir := "src"
  buildDir := "artifacts"
  leanLibDir := "objects"
lean_lib Demo
''', encoding="utf-8")
            (work / "src").mkdir()
            source = "/-- A theorem from a Lean-configured project. -/\n" \
                     "theorem value : True := by sorry\n"
            (work / "src/Demo.lean").write_text(source, encoding="utf-8")
            run(work, "lake", "build", "Demo")  # populate the configuration cache
            run(work, self.shell, native_path(WRAPPER), "Demo")
            exported = work / ".lake/build/leanquote/src/Demo.leanquote"
            text = exported.read_text(encoding="utf-8")
            headers, entries, snapshot = parse_export(text)
            self.assertEqual(headers["@@source"], "src/Demo.lean")
            self.assertEqual(headers["@@olean"], "artifacts/objects/Demo.olean")
            trace = json.loads((work / "artifacts/objects/Demo.trace")
                               .read_text(encoding="utf-8"))
            self.assertEqual(headers["@@trace"], trace["depHash"])
            self.assertIn("sorryAx", entries["value"]["axioms"])
            self.assertEqual(snapshot, source.splitlines())
            # The documented direct CLI must bootstrap too, with no extra flags.
            run(work, "lake", "env", "lean", "--run", native_path(CLI),
                "Demo", "src/Demo.lean", "direct.leanquote")
            self.assertEqual((work / "direct.leanquote").read_text(encoding="utf-8"), text)

    def test_crlf_source_positions_and_doc_split(self):
        old = self.src.read_bytes()
        try:
            self.src.write_bytes(SOURCE.replace("\n", "\r\n").encode("utf-8"))
            self.direct("package-src/lib-src/Demo.lean", "crlf.leanquote")
            _, entries, snapshot = parse_export(
                (self.work / "crlf.leanquote").read_text(encoding="utf-8"))
            self.assertEqual(entries, self.entries)
            self.assertEqual(snapshot, self.snapshot)
        finally:
            self.src.write_bytes(old)

    def test_rebuild_tracks_dependency_axioms_with_unchanged_source(self):
        old = self.dep.read_text(encoding="utf-8")
        try:
            self.dep.write_text("theorem dependency : True := by sorry\n", encoding="utf-8")
            self.direct("package-src/lib-src/Demo.lean", "updated.leanquote")
            headers, entries, snapshot = parse_export(
                (self.work / "updated.leanquote").read_text(encoding="utf-8"))
            self.assertNotEqual(headers["@@trace"], self.headers["@@trace"])
            self.assertEqual(snapshot, self.snapshot)
            self.assertIn("sorryAx", entries["Example.usesDependency"]["axioms"])
            trace = json.loads((self.work / headers["@@olean"]).with_suffix(".trace")
                               .read_text(encoding="utf-8"))
            self.assertEqual(headers["@@trace"], trace["depHash"])
        finally:
            self.dep.write_text(old, encoding="utf-8")

    def test_source_edit_is_rebuilt_before_export(self):
        old = self.src.read_bytes()
        changed = SOURCE.replace("theorem usesAssumed : True := assumed",
                                 "theorem usesAssumed : True := by trivial")
        try:
            self.src.write_text(changed, encoding="utf-8")
            self.direct("package-src/lib-src/Demo.lean", "source-edited.leanquote")
            headers, entries, snapshot = parse_export(
                (self.work / "source-edited.leanquote").read_text(encoding="utf-8"))
            self.assertNotEqual(headers["@@trace"], self.headers["@@trace"])
            self.assertEqual(entries["Example.usesAssumed"]["axioms"], [])
            self.assertEqual(entries["Example.usesAssumed"]["code"],
                             ["theorem usesAssumed : True := by trivial"])
            self.assertEqual(snapshot, changed.splitlines())
        finally:
            self.src.write_bytes(old)

    def test_uncompilable_source_is_not_exported(self):
        old = self.src.read_bytes()
        try:
            self.src.write_text(SOURCE + "def broken : Nat :=\n", encoding="utf-8")
            output = self.direct("package-src/lib-src/Demo.lean", "broken.leanquote",
                                 success=False)
            self.assertIn("lake build Demo failed", output)
            self.assertFalse((self.work / "broken.leanquote").exists())
        finally:
            self.src.write_bytes(old)

    def test_ambiguous_lake_sources_are_rejected(self):
        config = self.work / "lakefile.toml"
        old = config.read_text(encoding="utf-8")
        other = self.work / "package-src" / "other"
        other.mkdir()
        (other / "Demo.lean").write_text("def shadow : Nat := 0\n", encoding="utf-8")
        try:
            config.write_text(old + '''
[[lean_lib]]
name = "Other"
roots = ["Demo"]
srcDir = "other"
''', encoding="utf-8")
            output = self.direct("package-src/lib-src/Demo.lean", success=False)
            self.assertIn("ambiguous Lake module Demo", output)
        finally:
            config.write_text(old, encoding="utf-8")


if __name__ == "__main__":
    unittest.main()
