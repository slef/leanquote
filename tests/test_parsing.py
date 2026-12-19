"""Source-parser integration tests; run with python3 tests/test_parsing.py.

Set LEANQUOTE_TEX_ENGINE to pdflatex, lualatex, or xelatex. If Lean is available,
the representative source fixtures are also checked by Lean itself.
"""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import textwrap
import unittest

from tex_support import CAPTURE, captured_quotes


ENGINE = os.environ.get("LEANQUOTE_TEX_ENGINE", "pdflatex")
PACKAGE = Path(__file__).resolve().parents[1] / "latex" / "leanquote.sty"


def source(text):
    return textwrap.dedent(text).strip() + "\n"


NAMESPACES = source("""
    namespace A
    def foo : Nat := 1
    public noncomputable section Inner
    namespace Nested.Deep
    def foo : Nat := 2
    end Nested.Deep
    end Inner
    mutual
      def helper : Nat := 0
    end
    def after : Nat := 3
    end A
    namespace B
    def foo : Nat := 4
    end B
    def Root.child : Nat := 5
    namespace Outer
    def _root_.globalValue : Nat := 6
    end Outer
""")

COMMENTS = source('''
    /- Ordinary comment.
    def phantom : Nat := 0
    /- nested comment -/
    def nestedGhost : Nat := 0
    namespace Wrong
    -/
    def text : String := "start
    def stringGhost : Nat := 0
    /-- fake documentation -/
    end"
    /-- Real documentation.
    /- Nested documentation comment. -/
    More documentation. -/
    @[simp]
    def phantom : Nat := 7
''')

METADATA = source("""
    /-- Unrelated documentation. -/
    @[simp] def previous : Nat := 1
    def wanted : Nat := 2
    /-- Kept documentation. -/
    @[simp]
    def kept : Nat := 3
""")

PROOFS = source(r'''
    module
    public theorem escaped (s : String := "a\" ] := ( /- --") : s = s := by
      rfl
    public theorem multiline
        (s : String := "first
    := ] -- /-
    last")
        /- outside comment with := ]
        /- nested -/ ) -/
        : s = s := by
      rfl
    theorem literal : "]:=" = "]:=" := by
      rfl
    public def body : String := "keep := [ /- --"
    public meta def helper : Nat := 8
    theorem character (c : Char := '"') : c = c := by
      rfl
    theorem raw (s : String := r##"quote " ] := /- --"##) : s = s := by
      rfl
    theorem unicode ⦃s : String⦄ : s = s := by
      rfl
''')

IMPORTS = source('''
    /- Copyright.
    /- Nested header. -/
    import Fake.Header
    -/
    module
    public import Init
    /- Between imports.
    /- nested -/
    import Fake.Middle
    -/
    meta import Lean
    -- import Fake.Line
    /- another comment -/
    import Init.Data.Nat.Basic -- retained trailing comment
    def text : String := "import Fake.String"
''')

INTERPOLATION = source(r'''
    def text : String := s!"{"first
    def phantom : Nat := 99
    last"}"
    def nested : String := s!"outer {s!"inner {r##"first
    def rawGhost : Nat := 99
    last"##}"} tail"
    def holes : String := s!"{ /- } " /- nested -/ -/
      ( { val := 1, isLt := by decide } : Fin 2).val
      -- } "
    } {'}'} {'"'} {'{'} {'\\'}"
    theorem interpolation : s!"{"first
    := ] -- /-
    last"}" = s!"{"first
    := ] -- /-
    last"}" := by
      rfl
    theorem nestedInterpolation : s!"{s!"{r#"a := ] } "#}"}" = "a := ] } " := by
      rfl
    def afterInterpolation : Nat := 7
''')

ESCAPED_NAMES = source('''
    namespace «A B»
    def foo : Nat := 1
    namespace «C D».Deep
    def «value with spaces» : Nat := 2
    def «dot.name».«leaf name» : Nat := 3
    def _root_.«global name» : Nat := 4
    end «C D».Deep
    def after : Nat := 5
    end «A B»
    namespace «A.B»
    def foo : Nat := 6
    end «A.B»
    namespace «comment/- and "quote»
    def «dash-- and /- comment» : Nat := 7
    end «comment/- and "quote»
    def «ordinary» : Nat := 8
''')

MULTILINE_IMPORTS = source('''
    /- header
    -/ import /- before module -/ Init /- first
    continued /- nested -/ -/ /- second -/ import Lean /- third
    -/ /- fourth -/
    import Init.«Data».Nat.Basic /- fifth -/ -- sixth
    def after : Nat := 1
''')


class ParsingTests(unittest.TestCase):
    def test_header_and_whitespace_fast_paths(self):
        lean = ("import Init\n/-- First declaration. -/\n\t\n"
                "def first : Nat :=\n  1\n\t\n"
                "namespace Inner\ndef second : Nat := 2\nend Inner\n")
        snippets, _ = self.compile(lean, r"\leanquote[doc,imports]{first,Inner.second}")
        self.assertEqual(snippets, [
            "import Init\n\n/-- First declaration. -/\ndef first : Nat :=\n  1\n\ndef second : Nat := 2",
        ])

    def test_prelude_and_split_import_commands(self):
        for lean, expected in [
            ('prelude\nimport Init\n', 'prelude\nimport Init'),
            ('import\n  Init\n', 'import\nInit'),
            ('import /- first\nsecond -/ Init\n', 'import\nInit'),
        ]:
            with self.subTest(lean=lean):
                snippets, _ = self.compile(lean, r"\leanquote[imports]{}")
                self.assertEqual(snippets, [expected])
                exported = '@@leanquote-export 1\n' + ''.join(
                    '@@src ' + line + '\n' for line in lean.splitlines())
                saved, _ = self.compile('', r"\leanquote[file=Saved.leanquote,imports]{}", export=exported)
                self.assertEqual(saved, snippets)

    def test_split_import_all_preserves_module_name(self):
        for command in ['import all\n  Lean', 'import\n  all\n  Lean',
                        'import /- first -/ all /- second\n  continued -/ Lean',
                        'import\n  /- first -/ all\n  /- second -/ Lean']:
            with self.subTest(command=command):
                lean = 'module\n' + command + '\ndef after : Nat := 1\n'
                snippets, _ = self.compile(lean, r'\leanquote[imports]{}',
                                           olean=bool(shutil.which('lean')))
                self.assertEqual(snippets[0].split(), ['module', 'import', 'all', 'Lean'])
                exported = '@@leanquote-export 2\n' + ''.join(
                    '@@src ' + line + '\n' for line in lean.splitlines())
                saved, _ = self.compile('', r'\leanquote[file=Saved.leanquote,imports]{}',
                                        export=exported)
                self.assertEqual(saved, snippets)

    def test_class_inductive_names_are_found_from_source(self):
        declaration = 'class inductive Truth : Prop where\n  | intro : Truth'
        lean = ('namespace A\n/-- A class. -/\n' + declaration +
                '\nclass «inductive» : Prop where\nend A\ndef after : Nat := 1\n')
        snippets, _ = self.compile(lean, r'\leanquote[doc]{A.Truth}'
            r'\leanquote{A.«inductive»}\leanquote{after}', olean=bool(shutil.which('lean')))
        self.assertEqual(snippets, ['/-- A class. -/\n' + declaration,
                                   'class «inductive» : Prop where', 'def after : Nat := 1'])

    def test_imports_stop_at_inline_declarations(self):
        for header, expected in [
            ('import Init', 'import Init'),
            ('import Init /- gap -/', 'import Init'),
            ('import Init import Lean', 'import Init import Lean'),
            ('module prelude public import Init', 'module prelude public import Init'),
            ('module import Init public', 'module import Init'),
            ('import\n Init', 'import\nInit'),
            ('module\nmeta import all\n Lean', 'module\nmeta import all\nLean'),
            ('import Init.«Data».Nat.Basic', 'import Init.«Data».Nat.Basic'),
        ]:
            with self.subTest(header=header):
                lean = header + ' def after : Nat := 1\n'
                snippets, _ = self.compile(lean, r'\leanquote[imports]{}',
                                           olean=bool(shutil.which('lean')))
                self.assertEqual(snippets, [expected])
                exported = '@@leanquote-export 2\n' + ''.join(
                    '@@src ' + line + '\n' for line in lean.splitlines())
                saved, _ = self.compile('', r'\leanquote[file=Saved.leanquote,imports]{}',
                                        export=exported)
                self.assertEqual(saved, snippets)

    @unittest.skipUnless(shutil.which("lean"), "Lean is not installed")
    def test_multiline_escaped_identifier_cannot_declare_a_phantom(self):
        lean = 'def «first\ndef phantom : Nat := 99\nlast» : Nat := 1\n'
        _, output = self.compile(
            lean, r"\leanquote[olean=Fixture.olean,verify=true]{phantom}",
            success=False, olean=True,
        )
        self.assertIn("not found", output)

    def test_proof_hiding_ignores_escaped_identifier_punctuation(self):
        declarations = [
            'theorem «a:=b» : True := by trivial',
            'theorem escapedBinder («x(» : Nat) : «x(» = «x(» := by rfl',
            'theorem multilineName («first\n:= ( /- --\nlast» : Nat) : True := by trivial',
        ]
        for name, declaration in zip(['«a:=b»', 'escapedBinder', 'multilineName'], declarations):
            with self.subTest(name=name):
                expected = declaration.rsplit(' := by', 1)[0] + ' := ...'
                snippets, _ = self.compile(declaration + '\n',
                    r"\leanquote[proof=false]{" + name + "}")
                self.assertEqual(snippets, [expected])
                exported = ('@@leanquote-export 1\n@@begin ' + name + '\n@@axioms\n' +
                            declaration + '\n@@end\n')
                snippets, _ = self.compile('',
                    r"\leanquote[file=Saved.leanquote,proof=false]{" + name + "}", export=exported)
                self.assertEqual(snippets, [expected])

    def test_source_equation_proofs_are_kept_conservatively(self):
        declaration = 'theorem equation : (n : Nat) → n = n\n  | _ => rfl\n'
        expected = declaration.strip()
        snippets, _ = self.compile(declaration, r"\leanquote[proof=false]{equation}")
        self.assertEqual(snippets, [expected])
        exported = '@@leanquote-export 1\n@@begin equation\n@@axioms\n' + declaration + '@@end\n'
        snippets, _ = self.compile('', r"\leanquote[file=Saved.leanquote,proof=false]{equation}", export=exported)
        self.assertEqual(snippets, [expected])

    def test_match_type_alternatives_are_not_equation_proofs(self):
        declaration = ('theorem matchType : match true with\n'
                       '  | true => True\n  | false => True := by trivial\n')
        expected = declaration.strip()
        snippets, _ = self.compile(declaration, r"\leanquote[proof=false]{matchType}", olean=bool(shutil.which("lean")))
        self.assertEqual(snippets, [expected])
        exported = '@@leanquote-export 1\n@@begin matchType\n@@axioms\n' + declaration + '@@end\n'
        snippets, _ = self.compile('', r"\leanquote[file=Saved.leanquote,proof=false]{matchType}", export=exported)
        self.assertEqual(snippets, [expected])

    def check_lean(self, work, filename, *, olean=False):
        command = ["lean"]
        if olean:
            command += ["-o", str(Path(filename).with_suffix(".olean"))]
        result = subprocess.run(
            command + [filename], cwd=work, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, encoding="utf-8",
            errors="replace", timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stdout)
        if olean:
            self.assertTrue((work / Path(filename).with_suffix(".olean")).is_file())

    def compile(self, lean, body, *, success=True, export=None, olean=False):
        with tempfile.TemporaryDirectory(prefix="leanquote-parsing-") as directory:
            work = Path(directory)
            shutil.copyfile(PACKAGE, work / "leanquote.sty")
            (work / "Fixture.lean").write_text(lean, encoding="utf-8")
            if olean:
                self.check_lean(work, "Fixture.lean", olean=True)
            if export is not None:
                (work / "Saved.leanquote").write_text(export, encoding="utf-8")
            (work / "parsing.tex").write_text("\n".join([
                r"\documentclass{article}", r"\usepackage[T1]{fontenc}",
                r"\usepackage{leanquote}", CAPTURE,
                r"\leanquotesetup{verify=false,box=false}",
                r"\leanquotesetup{file=Fixture.lean}",
                r"\begin{document}", body, r"\end{document}", "",
            ]), encoding="utf-8")
            result = subprocess.run(
                [ENGINE, "-halt-on-error", "-interaction=nonstopmode", "parsing.tex"],
                cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace", timeout=60,
            )
            self.assertEqual(result.returncode == 0, success, result.stdout[-5000:])
            return captured_quotes(work), result.stdout

    def test_namespaces_sections_and_dotted_suffixes(self):
        snippets, output = self.compile(NAMESPACES, r'''
\leanquote{A.foo}
\leanquote{A.Nested.Deep.foo}
\leanquote{Deep.foo}
\leanquote{A.after}
\leanquote{B.foo}
\leanquote{Root.child}
\leanquote{globalValue}
''')
        self.assertEqual(snippets, [f"def {name} : Nat := {value}" for name, value in [
            ("foo", 1), ("foo", 2), ("foo", 2), ("after", 3), ("foo", 4),
            ("Root.child", 5), ("_root_.globalValue", 6),
        ]])
        self.assertNotIn("matches several declarations", output)
        snippets, output = self.compile(NAMESPACES, r"\leanquote{foo}")
        self.assertEqual(snippets, ["def foo : Nat := 1"])
        self.assertIn("matches several declarations", output)

    def test_standard_declaration_forms_and_required_suffixes(self):
        declarations = [
            "class abbrev Alias (α : Type) := Inhabited α",
            "coinductive Pulse : Prop where\n  | step : Pulse → Pulse",
            "instance (priority := 100) preferred : Inhabited Nat := ⟨0⟩",
            "local instance localNat : Inhabited Nat := ⟨0⟩",
            "scoped instance scopedNat : Inhabited Nat := ⟨0⟩",
            "def loop : Option Nat := loop\npartial_fixpoint",
        ]
        lean = "namespace Scoped\n" + "\n".join(declarations) + "\nend Scoped\n"
        names = ["Alias", "Pulse", "preferred", "localNat", "scopedNat", "loop"]
        body = "".join(r"\leanquote[proof=false]{Scoped." + name + "}" for name in names)
        snippets, _ = self.compile(lean, body, olean=bool(shutil.which("lean")))
        self.assertEqual(snippets, declarations)
        self.compile(lean, r"\leanquote{abbrev}", success=False)

    def test_lambda_statements_with_bridge_proofs(self):
        declarations = [
            "theorem bridgeFun (d : ℕ) (hd : 3 ≤ d) :\n"
            "  CoREComplete fun P : Prototile d => Connected P ∧ Tiles P :=\n"
            "  AbstractBridge.foo d hd",
            "theorem bridgeLambda (d : ℕ) (hd : 3 ≤ d) :\n"
            "  CoREComplete λ P : Prototile d => Connected P ∧ Tiles P := AbstractBridge.foo d hd",
            "theorem grouped : True := id (id trivial)",
        ]
        body = "".join(r"\leanquote[proof=false]{" + decl.split()[1] + "}"
                       for decl in declarations)
        snippets, output = self.compile("\n".join(declarations) + "\n", body)
        self.assertEqual(snippets, [decl.split(" :=")[0] + " := ..." for decl in declarations])
        self.assertNotIn("Cannot safely hide", output)

    def test_ambiguous_lambda_statements_and_term_proofs_stay_complete(self):
        declarations = [
            "theorem binding : All fun x => let p := True; p := trivial",
            "theorem casesFun : All fun | _ => True := trivial",
            "theorem action : All fun x => Id.run do return True := trivial",
            "theorem conditional : All λ x => if x then True else True := trivial",
            "theorem letLambda : let_λ p := True; p := trivial",
            "theorem assignment : PickType False := id True := trivial",
            "theorem branch : PickType False := id True\n  | _ => trivial",
            "theorem fields : PickType False := id EmptyTruth where",
            "theorem separator : True := f x; g y",
            "theorem unmatched : True := id (id trivial",
        ]
        body = "".join(r"\leanquote[proof=false]{" + decl.split()[1] + "}"
                       for decl in declarations)
        snippets, output = self.compile("\n".join(declarations) + "\n", body)
        self.assertEqual(snippets, declarations)
        self.assertEqual(output.count("Cannot safely hide"), len(declarations))

    def test_term_proofs_and_custom_delimiters(self):
        declarations = [
            "theorem reference : True := True.intro",
            "theorem argument : True ∧ True := And.intro trivial trivial",
            "theorem bracketed : (let p := True; p) := by trivial",
        ]
        lean = "\n".join(declarations) + "\n"
        body = "".join(r"\leanquote[proof=false]{" + name + "}"
                       for name in ["reference", "argument", "bracketed"])
        snippets, output = self.compile(lean, body, olean=bool(shutil.which("lean")))
        self.assertEqual(snippets, ["theorem reference : True := ...",
                                   "theorem argument : True ∧ True := ...",
                                   "theorem bracketed : (let p := True; p) := ..."])
        self.assertNotIn("Cannot safely hide", output)

        # A custom statement notation may itself contain :=. A candidate whose
        # remaining text contains another delimiter must never become a quote.
        custom = ('local notation "PickType " p " := " q => q\n'
                  'theorem custom : PickType False := True := by trivial\n')
        snippets, output = self.compile(custom, r"\leanquote[proof=false]{custom}",
                                       olean=bool(shutil.which("lean")))
        self.assertEqual(snippets, [custom.splitlines()[1]])
        self.assertIn("Cannot safely hide", output)

    def test_tactic_term_in_statement_notation_keeps_full_declaration(self):
        declarations = [
            "theorem custom : PickType False := by exact True := by trivial",
            "theorem equation : PickType False := by exact (Nat → True)\n  | _ => trivial",
            "theorem whereTerm : PickType False := by exact EmptyTruth where",
        ]
        lean = ('local notation "PickType " _p " := " q => q\n'
                'structure EmptyTruth : Prop where\n' + "\n".join(declarations) + "\n")
        body = "".join(r"\leanquote[proof=false]{" + name + "}"
                       for name in ["custom", "equation", "whereTerm"])
        snippets, output = self.compile(lean, body, olean=bool(shutil.which("lean")))
        self.assertEqual(snippets, declarations)
        self.assertEqual(output.count("Cannot safely hide"), 3)
        for version in (1, 2):
            with self.subTest(version=version):
                exported = f"@@leanquote-export {version}\n" + "".join(
                    "@@begin " + declaration.split()[1] + "\n@@axioms\n" + "".join(
                        ("@@code " if version == 2 else "") + line + "\n"
                        for line in declaration.splitlines()) + "@@end\n"
                    for declaration in declarations)
                snippets, output = self.compile("", body.replace("[proof=false]",
                    "[proof=false,file=Saved.leanquote]"), export=exported)
                self.assertEqual(snippets, declarations)
                self.assertEqual(output.count("Cannot safely hide"), 3)

    def test_unknown_qualified_names_error(self):
        for name in ["Missing.foo", "Missing.child", "A.Inner.after", "A.globalValue"]:
            with self.subTest(name=name):
                _, output = self.compile(NAMESPACES, r"\leanquote{" + name + "}", success=False)
                self.assertIn("not found", output)

    def test_escaped_namespace_and_declaration_components(self):
        snippets, _ = self.compile(ESCAPED_NAMES, r'''
\leanquote{«A B».foo}
\leanquote{«A B».«C D».Deep.«value with spaces»}
\leanquote{Deep.«dot.name».«leaf name»}
\leanquote{«global name»}
\leanquote{_root_.«global name»}
\leanquote{_root_.«A B».foo}
\leanquote{«A B».after}
\leanquote{«A.B».foo}
\leanquote{«comment/- and "quote».«dash-- and /- comment»}
\leanquote{ordinary}
''')
        self.assertEqual(snippets, [
            "def foo : Nat := 1", "def «value with spaces» : Nat := 2",
            "def «dot.name».«leaf name» : Nat := 3",
            "def _root_.«global name» : Nat := 4",
            "def _root_.«global name» : Nat := 4", "def foo : Nat := 1", "def after : Nat := 5",
            "def foo : Nat := 6", 'def «dash-- and /- comment» : Nat := 7',
            "def «ordinary» : Nat := 8",
        ])
        for name in ["A.B.foo", "B».foo", "«A B».«global name»", "name».«leaf name»", "_root_.foo"]:
            with self.subTest(name=name):
                _, output = self.compile(ESCAPED_NAMES, r"\leanquote{" + name + "}", success=False)
                self.assertRegex(output, r"not\s+(?:\(leanquote\)\s*)?found")

    @unittest.skipUnless(shutil.which("lean"), "Lean is not installed")
    def test_adjacent_character_literal_cannot_expose_verified_phantom(self):
        lean = ('def character : Unit → Char := fun _ =>'+chr(39)+chr(34)+chr(39)+'\n'
                'def text : String := "first\ndef phantom : Nat := 99\nlast"\n'
                'def afterCharacter : Nat := 1\n')
        _, output = self.compile(lean,
            r"\leanquote[olean=Fixture.olean,verify=true]{phantom}", success=False, olean=True)
        self.assertIn("not found", output)
        snippets, _ = self.compile(lean, r"\leanquote{afterCharacter}")
        self.assertEqual(snippets, ["def afterCharacter : Nat := 1"])

    def test_nested_comments_strings_and_documentation(self):
        snippets, output = self.compile(COMMENTS, r"\leanquote[doc]{phantom}\leanquote{text}")
        self.assertEqual(snippets, [
            "/-- Real documentation.\n/- Nested documentation comment. -/\n"
            "More documentation. -/\n@[simp]\ndef phantom : Nat := 7",
            'def text : String := "start\ndef stringGhost : Nat := 0\n'
            '/-- fake documentation -/\nend"',
        ])
        self.assertNotIn("matches several declarations", output)
        for name in ["nestedGhost", "stringGhost"]:
            with self.subTest(name=name):
                _, output = self.compile(COMMENTS, r"\leanquote{" + name + "}", success=False)
                self.assertIn("not found", output)

    @unittest.skipUnless(shutil.which("lean"), "Lean is not installed")
    def test_syntax_quotation_cannot_expose_verified_phantom(self):
        lean = ("import Lean\nopen Lean\n"
                "def quoted : MacroM (TSyntax `command) := `(command|\n"
                "def phantom : Nat := 99\n)\n"
                "def afterQuote : Nat := 1\n")
        _, output = self.compile(lean,
            r"\leanquote[olean=Fixture.olean,verify=true]{phantom}", success=False, olean=True)
        self.assertIn("not found", output)
        snippets, _ = self.compile(lean, r"\leanquote{quoted}\leanquote{afterQuote}")
        self.assertEqual(snippets, [
            "def quoted : MacroM (TSyntax `command) := `(command|\n"
            "def phantom : Nat := 99\n)",
            "def afterQuote : Nat := 1",
        ])

    @unittest.skipUnless(shutil.which("lean"), "Lean is not installed")
    def test_builtin_interpolation_cannot_expose_verified_phantoms(self):
        for call, typ in [
            ("dbg_trace", "IO Unit"),
            ("throwError", "Lean.CoreM Unit"),
            ("throwErrorAt (← Lean.getRef)", "Lean.CoreM Unit"),
            ('throwErrorAt (Lean.Syntax.mkStrLit "{ ordinary")', "Lean.CoreM Unit"),
        ]:
            with self.subTest(call=call):
                lean = ('import Lean\nopen Lean\n'
                        'def message : ' + typ + ' := do\n  ' + call +
                        ' /- comment -/\n    "{"first\n'
                        'def phantom : Nat := 99\nlast"}"\n  pure ()\n'
                        'def afterMessage : String := "ordinary { brace"\n')
                _, output = self.compile(lean,
                    r"\leanquote[olean=Fixture.olean,verify=true]{phantom}",
                    success=False, olean=True)
                self.assertIn("not found", output)
                snippets, _ = self.compile(lean, r"\leanquote{afterMessage}")
                self.assertEqual(snippets, ['def afterMessage : String := "ordinary { brace"'])
        lean = ('import Lean\n'
                'def qualified : Lean.CoreM Unit := Lean.throwError "{ ordinary"\n'
                'def plainMessage : Lean.MessageData := m!"oops"\n'
                'def nonliteral : Lean.CoreM Unit := do\n'
                '  let _ ← (throwError plainMessage : Lean.CoreM Unit)\n'
                '  let _ := "{ ordinary"\n  pure ()\n'
                'def afterOrdinary : Nat := 42\n')
        snippets, _ = self.compile(lean, r"\leanquote{afterOrdinary}", olean=True)
        self.assertEqual(snippets, ["def afterOrdinary : Nat := 42"])

    def test_inline_attributes_do_not_leak_metadata(self):
        snippets, _ = self.compile(METADATA, r"\leanquote[doc]{wanted}\leanquote[doc]{kept}")
        self.assertEqual(snippets, [
            "def wanted : Nat := 2",
            "/-- Kept documentation. -/\n@[simp]\ndef kept : Nat := 3",
        ])

    @unittest.skipUnless(shutil.which("lean"), "Lean is not installed")
    def test_bang_functions_do_not_start_interpolation(self):
        lean = ('def number : Nat := String.toNat! "{"\n'
                'open String\n'
                'def another : Nat := toNat! "{"\n'
                'def echo! (text : String) : String := text\n'
                'def text : String := echo! "{ ordinary"\n'
                'def target : Nat := 1\n')
        snippets, _ = self.compile(lean, r"\leanquote{target}", olean=True)
        self.assertEqual(snippets, ["def target : Nat := 1"])

    @unittest.skipUnless(shutil.which("lean"), "Lean is not installed")
    def test_string_gaps_keep_real_declarations_and_reject_phantoms(self):
        ordinary = 'def ordinary : String := "first' + chr(92) + '\n"'
        interpolated = ('def text : String := s!"first' + chr(92) +
                        '\n{"hello\ndef phantom : Nat := 99\nlast"}"')
        lean = ordinary + '\n' + interpolated + '\ndef after : Nat := 1\n'
        _, output = self.compile(lean,
            r'\leanquote[olean=Fixture.olean,verify=true]{phantom}', success=False, olean=True)
        self.assertIn('not found', output)
        snippets, _ = self.compile(lean,
            r'\leanquote{ordinary}\leanquote{text}\leanquote{after}', olean=True)
        self.assertEqual(snippets, [ordinary, interpolated, 'def after : Nat := 1'])

    def test_string_gaps_preserve_proof_statement_offsets(self):
        declaration = ('theorem gapProof : s!"first' + chr(92) +
                       '\n{"a:=b"}" = "firsta:=b" := by rfl')
        body = r'\leanquote[proof=false]{gapProof}'
        snippets, _ = self.compile(declaration + '\n', body, olean=bool(shutil.which('lean')))
        expected = [declaration.rsplit(' := by', 1)[0] + ' := ...']
        self.assertEqual(snippets, expected)
        exported = '@@leanquote-export 2\n@@begin gapProof\n@@axioms\n' + ''.join(
            '@@code ' + line + '\n' for line in declaration.splitlines()) + '@@end\n'
        saved, _ = self.compile('', body.replace('[proof=false]',
            '[proof=false,file=Saved.leanquote]'), export=exported)
        self.assertEqual(saved, expected)

    def test_leading_bar_operators_are_not_equation_proofs(self):
        declarations = [
            'theorem bitwise : (1 : Nat)\n  ||| 2 = 3 := by decide',
            'theorem boolean : true\n  || false := by decide',
            'theorem pipe : Nat.succ 0\n  |> (· = 1) := by rfl',
        ]
        names = [decl.split()[1] for decl in declarations]
        body = ''.join(r'\leanquote[proof=false]{' + name + '}' for name in names)
        snippets, _ = self.compile('\n'.join(declarations) + '\n', body,
                                    olean=bool(shutil.which('lean')))
        expected = [decl.rsplit(' := by', 1)[0] + ' := ...' for decl in declarations]
        self.assertEqual(snippets, expected)
        exported = '@@leanquote-export 2\n' + ''.join(
            '@@begin ' + name + '\n@@axioms\n' + ''.join(
                '@@code ' + line + '\n' for line in decl.splitlines()) + '@@end\n'
            for name, decl in zip(names, declarations))
        saved, _ = self.compile('', body.replace('[proof=false]',
            '[proof=false,file=Saved.leanquote]'), export=exported)
        self.assertEqual(saved, expected)

    def test_proof_hiding_uses_lexical_state_and_modifiers(self):
        snippets, _ = self.compile(PROOFS, r'''
\leanquote[proof=false]{escaped}
\leanquote[proof=false]{multiline}
\leanquote[proof=false]{literal}
\leanquote[proof=false]{body}
\leanquote[proof=false]{helper}
\leanquote[proof=false]{character}
\leanquote[proof=false]{raw}
\leanquote[proof=false]{unicode}
''')
        escaped = PROOFS.splitlines()[1].split(" := by")[0] + " := ..."
        multiline = PROOFS.split("public theorem multiline\n", 1)[1].split(" := by", 1)[0]
        self.assertEqual(snippets, [
            escaped, "public theorem multiline\n" + multiline + " := ...",
            'theorem literal : "]:=" = "]:=" := ...',
            'public def body : String := "keep := [ /- --"',
            "public meta def helper : Nat := 8",
            "theorem character (c : Char := '\"') : c = c := ...",
            'theorem raw (s : String := r##"quote " ] := /- --"##) : s = s := ...',
            'theorem unicode ⦃s : String⦄ : s = s := ...',
        ])

    def test_complex_result_types_keep_complete_declarations(self):
        declarations = [
            "theorem proofLet : let p := True; p := by trivial",
            "theorem proofHave : have p := True; p := by trivial",
            "theorem proofNested : let p := let q := True; q; p := by trivial",
            "theorem proofMultiline :\n  let p := True\n  have q := p\n  q := by trivial",
            "theorem doType :\n    Id.run do\n      let mut p := False\n"
            "      p := True\n      return p\n := by trivial",
            "theorem doAssigned :\n    Id.run do\n      let mut p := False\n"
            "      if true then\n        p := True\n      return p\n := by trivial",
            "theorem doSemicolon :\n    Id.run do\n      let mut p := False; p := True\n"
            "      return p\n := by trivial",
            "theorem inlineDo : Id.run do\n    let mut p := False\n    p := True\n"
            "    return p\n := by trivial",
            "theorem inlineProof : Id.run do\n    let mut p := False\n    p := True\n"
            "    return p := by trivial",
            "theorem returnElse :\n    Id.run do\n      let mut p := False\n"
            "      if true then return True else p := True\n      return p\n := by trivial",
            "theorem doMatch :\n    Id.run do\n      let mut p := False\n"
            "      match true with\n      | true => p := True\n      | false => p := False\n"
            "      return p\n := by trivial",
            "theorem returnIf : Id.run do\n    return if true then True else False := by trivial",
            "theorem separateElse :\n    Id.run do\n      let mut p := False\n"
            "      if true then\n        return True\n      else\n        p := True\n"
            "      return p\n := by trivial",
            "theorem branchLet : Id.run do\n    let mut p := True\n"
            "    match true with\n    | true =>\n      let _q := p\n"
            "    | false => p := False\n    return p\n := by change True; trivial",
            "theorem branchIf : Id.run do\n    let mut p := False\n"
            "    match true with\n    | true => if true then return True else p := True\n"
            "    | false => p := True\n    return p\n := by change True; trivial",
            "theorem branchIfMultiline : Id.run do\n    let mut p := False\n"
            "    match true with\n    | true =>\n      if true then return True else p := True\n"
            "    | false => p := True\n    return p\n := by change True; trivial",
            "theorem branchUnless : Id.run do\n    let mut p := False\n"
            "    match true with\n    | true => unless false do return True\n"
            "    | false => p := True\n    return p\n := by change True; trivial",
            "theorem caught :\n    let result : Except String Prop := do\n"
            "      let mut p := False\n      try return True catch _ => p := True\n"
            "      return p\n    result.toOption.getD False := by change True; trivial",
            "theorem separateCatch :\n    let result : Except String Prop := do\n"
            "      let mut p := False\n      try\n        return True\n"
            "      catch _ =>\n        p := True\n      return p\n"
            "    result.toOption.getD False := by change True; trivial",
            "theorem matchedCatch :\n    let result : Except String Prop := do\n"
            "      let mut p := False\n      try\n        return True\n"
            "      catch\n      | _ => p := True\n      return p\n"
            "    result.toOption.getD False := by change True; trivial",
            "theorem monadicLet : Id.run do\n    let p ← pure True\n"
            "    return p := by trivial",
            "theorem monadicLetMultiline : Id.run do\n    let p ← pure True\n"
            "    return p\n := by trivial",
            "theorem asciiMonadicLet : Id.run do\n    let p <- pure True\n"
            "    return p := by trivial",
            "theorem patternLet : Id.run do\n    let some p ← pure (some True) | return False\n"
            "    return p := by trivial",
            "theorem ifLet : Id.run do\n    let mut p := False\n"
            "    if let some _ := some 0 then return True else p := True\n"
            "    return p\n := by change True; trivial",
            "theorem ifLetMultiline : Id.run do\n    let mut p := False\n"
            "    if let some _ := some 0 then\n      return True\n    else\n"
            "      p := True\n    return p\n := by change True; trivial",
            "theorem ifLetPure :\n    if let some _ := some 0 then True else False := by trivial",
            "theorem nestedIfLet : Id.run do\n    let mut p := False\n"
            "    if let some _ := some 0 then\n"
            "      if let some _ := some 1 then return True else p := True\n"
            "    else p := False\n    return p\n := by change True; trivial",
            "theorem conditionalReturn : Id.run do\n    let mut p := False\n"
            "    if let some _ := some 0 then\n"
            "      return if let some _ := some 1 then True else False\n"
            "    else p := True\n    return p\n := by change True; trivial",
            "theorem conditionalBinding : Id.run do\n    let mut p := False\n"
            "    if let some _ := some 0 then let q := True; return q else p := True\n"
            "    return p\n := by change True; trivial",
            "theorem patternFallback : Id.run do\n    let some p ← pure (some True)\n"
            "      | return False\n    return p := by trivial",
            "theorem inlineMatchReturn : Id.run do\n    let mut p := False\n"
            "    match true with | true => return True | false => p := True\n"
            "    return p\n := by change True; trivial",
            "theorem guardedCatch :\n    let result : Except String Prop := do\n"
            "      let mut p := False\n      try return True catch | \"x\" => return True | _ => p := True\n"
            "      return p\n    result.toOption.getD False := by change True; trivial",
        ]
        # Exercise every statement against the same source and export indexes.
        names = [decl.split()[1] for decl in declarations]
        lean = "\n".join(declarations) + "\n"
        body = "".join(r"\leanquote[proof=false]{" + name + "}" for name in names)
        snippets, output = self.compile(lean, body, olean=bool(shutil.which("lean")))
        self.assertEqual(snippets, declarations)
        self.assertEqual(output.count("Cannot safely hide"), len(declarations))
        exported = "@@leanquote-export 2\n" + "".join(
            "@@begin " + name + "\n@@axioms\n" +
            "".join("@@code " + line + "\n" for line in decl.splitlines()) + "@@end\n"
            for name, decl in zip(names, declarations))
        saved, output = self.compile("", body.replace("[proof=false]",
            "[proof=false,file=Saved.leanquote]"), export=exported)
        self.assertEqual(saved, declarations)
        self.assertEqual(output.count("Cannot safely hide"), len(declarations))

    def test_where_proofs_are_hidden_before_the_fields(self):
        declarations = [
            "theorem whereProof : True ∧ True where\n  left := by trivial\n  right := by trivial",
            "theorem inlineWhere : WrappedTruth where proof := by trivial",
            "theorem qualifiedWhere : A.where := by trivial",
            "theorem headWhere : where.statement := by trivial",
        ]
        lean = ("structure WrappedTruth : Prop where\n  proof : True\n"
                "namespace A\ndef «where» : Prop := True\nend A\n"
                "namespace «where»\ndef statement : Prop := True\nend «where»\n" +
                "\n".join(declarations) + "\n")
        body = "".join(r"\leanquote[proof=false]{" + decl.split()[1] + "}"
                       for decl in declarations)
        expected = declarations[:2] + [
            decl.rsplit(" := by", 1)[0] + " := ..." for decl in declarations[2:]]
        snippets, _ = self.compile(lean, body, olean=bool(shutil.which("lean")))
        self.assertEqual(snippets, expected)
        exported = "@@leanquote-export 2\n" + "".join(
            "@@begin " + decl.split()[1] + "\n@@axioms\n" +
            "".join("@@code " + line + "\n" for line in decl.splitlines()) + "@@end\n"
            for decl in declarations)
        snippets, _ = self.compile("", body.replace("[proof=false]",
            "[proof=false,file=Saved.leanquote]"), export=exported)
        self.assertEqual(snippets, expected)

    def test_unicode_match_suffix_does_not_expose_equation_proof(self):
        lean = ("def αmatch : Nat → Prop := fun n => n = n\n"
                "theorem proofUnicode : (n : Nat) → αmatch n\n  | _ => rfl\n")
        body = r"\leanquote[proof=false]{proofUnicode}"
        snippets, _ = self.compile(lean, body, olean=bool(shutil.which("lean")))
        expected = ["theorem proofUnicode : (n : Nat) → αmatch n\n  | _ => rfl"]
        self.assertEqual(snippets, expected)
        exported = ("@@leanquote-export 2\n@@begin proofUnicode\n@@axioms\n"
                    "@@code theorem proofUnicode : (n : Nat) → αmatch n\n"
                    "@@code   | _ => rfl\n@@end\n")
        saved, _ = self.compile("", body.replace("[proof=false]", "[proof=false,file=Saved.leanquote]"),
                                export=exported)
        self.assertEqual(saved, expected)

    def test_legacy_complex_bindings_keep_original_proofs(self):
        declarations = [
            "theorem letEq : let p : Nat → Prop | _ => True; p 0 := by trivial",
            "theorem haveEq : have p : Nat → Prop | _ => True; p 0 := by trivial",
            "theorem letLambda : let_λ p := True; p := by trivial",
            "theorem afterMatch : let p : Nat → Prop := fun n => match n with | _ => True; "
            "(n : Nat) → p n\n  | _ => trivial",
            "theorem multiLetEq :\n  let p : Nat → Prop\n    | 0 => True\n    | _ => True\n"
            "  p 0 := by trivial",
            "theorem outerMatch : match true with\n  | true => let p := True; p\n"
            "  | false => True := by trivial",
        ]
        names = [declaration.split()[1] for declaration in declarations]
        body = "".join(r"\leanquote[proof=false]{" + name + "}" for name in names)
        expected = declarations
        snippets, _ = self.compile("\n".join(declarations) + "\n", body,
                                   olean=bool(shutil.which("lean")))
        self.assertEqual(snippets, expected)
        exported = "@@leanquote-export 2\n" + "".join(
            "@@begin " + name + "\n@@axioms\n" +
            "".join("@@code " + line + "\n" for line in declaration.splitlines()) + "@@end\n"
            for name, declaration in zip(names, declarations))
        saved, _ = self.compile("", body.replace("[proof=false]",
                                "[proof=false,file=Saved.leanquote]"), export=exported)
        self.assertEqual(saved, expected)

    def test_export_proof_hiding_uses_same_scanner(self):
        declaration = PROOFS.split("public theorem escaped", 1)[1].split("public theorem multiline", 1)[0].strip()
        declaration = "public theorem escaped" + declaration
        exported = "@@leanquote-export 1\n@@begin escaped\n@@axioms\n" + declaration + "\n@@end\n"
        snippets, _ = self.compile("", r"\leanquote[file=Saved.leanquote,proof=false]{escaped}", export=exported)
        self.assertEqual(snippets, [declaration.split(" := by")[0] + " := ..."])

    def test_export_inline_doc_theorem_keeps_leading_space(self):
        exported = ("@@leanquote-export 2\n@@begin inline\n@@axioms\n"
                    "@@doc /-- Inline documentation. -/\n"
                    "@@code  theorem inline : True := by\n@@code   trivial\n@@end\n")
        snippets, _ = self.compile("", r"\leanquote[file=Saved.leanquote,doc,proof=false]{inline}", export=exported)
        self.assertEqual(snippets, ["/-- Inline documentation. -/\n theorem inline : True := ..."])

    @unittest.skipUnless(shutil.which("lean"), "Lean is not installed")
    def test_compiled_interpolated_strings_do_not_declare_phantoms(self):
        for name in ["phantom", "rawGhost"]:
            with self.subTest(name=name):
                _, output = self.compile(
                    INTERPOLATION,
                    r"\leanquote[file=Fixture.lean,olean=Fixture.olean,verify=true]{" + name + "}",
                    success=False, olean=True,
                )
                self.assertIn("not found", output)
                self.assertNotIn("UNVERIFIED", output)

    def test_interpolation_proof_cuts_preserve_source_offsets(self):
        snippets, _ = self.compile(INTERPOLATION, r'''
\leanquote{text}
\leanquote{nested}
\leanquote{holes}
\leanquote[proof=false]{interpolation}
\leanquote[proof=false]{nestedInterpolation}
\leanquote{afterInterpolation}
''')
        declarations = ["def text", "def nested", "def holes", "theorem interpolation",
                        "theorem nestedInterpolation", "def afterInterpolation"]
        expected = []
        for index, header in enumerate(declarations):
            declaration = header + INTERPOLATION.split(header, 1)[1]
            if index + 1 < len(declarations):
                declaration = declaration.split(declarations[index + 1], 1)[0]
            if header.startswith("theorem"):
                declaration = declaration.split(" := by", 1)[0] + " := ..."
            expected.append(declaration.strip())
        self.assertEqual(snippets, expected)
        exported = ("@@leanquote-export 1\n@@begin interpolation\n@@axioms\n" +
                    expected[3].removesuffix(" := ...") + " := by\n  rfl\n@@end\n")
        saved, _ = self.compile("", r"\leanquote[file=Saved.leanquote,proof=false]{interpolation}", export=exported)
        self.assertEqual(saved, [expected[3]])

    def test_imports_skip_nested_comments_between_commands(self):
        snippets, _ = self.compile(IMPORTS, r"\leanquote[imports]{}")
        self.assertEqual(snippets, [
            "module\npublic import Init\nmeta import Lean\n"
            "import Init.Data.Nat.Basic",
        ])
        exported = "@@leanquote-export 1\n" + "".join("@@src " + line + "\n" for line in IMPORTS.splitlines())
        saved, _ = self.compile("", r"\leanquote[imports,file=Saved.leanquote]{}", export=exported)
        self.assertEqual(saved, snippets)

    def test_import_modifiers_can_span_lines_and_comments(self):
        lean = ("module\npublic\n/- between modifier and import -/\nimport Init\n"
                "public\nmeta\nimport\nLean\n"
                "public\ndef value : Nat := 1\n")
        snippets, _ = self.compile(lean, r"\leanquote[imports]{}", olean=bool(shutil.which("lean")))
        self.assertEqual(snippets, ["module\npublic\nimport Init\npublic\nmeta\nimport\nLean"])
        exported = "@@leanquote-export 2\n" + "".join(
            "@@src " + line + "\n" for line in lean.splitlines())
        saved, _ = self.compile("", r"\leanquote[imports,file=Saved.leanquote]{}", export=exported)
        self.assertEqual(saved, snippets)

    def test_import_comments_spanning_command_lines(self):
        for lean in [MULTILINE_IMPORTS, source('''
            import Init /- comment
            continued -/
            import Lean
        '''), source('''
            /- header
            -/ import Init
            import Lean
        ''')]:
            with self.subTest(lean=lean):
                snippets, _ = self.compile(lean, r"\leanquote[imports]{}")
                exported = "@@leanquote-export 1\n" + "".join(
                    "@@src " + line + "\n" for line in lean.splitlines())
                saved, _ = self.compile("", r"\leanquote[imports,file=Saved.leanquote]{}", export=exported)
                self.assertEqual(saved, snippets)
                self.assertNotIn("/-", snippets[0])
                self.assertNotIn("-/", snippets[0])
                self.assertEqual(snippets[0].split(), [
                    "import", "Init", "import", "Lean", "import", "Init.«Data».Nat.Basic",
                ] if lean == MULTILINE_IMPORTS else ["import", "Init", "import", "Lean"])

    def test_fake_imports_do_not_start_a_header(self):
        snippets, output = self.compile(source('''
            /- /- nested -/
            import Fake.Comment
            -/
            def text : String := "import Fake.String"
        '''), r"\leanquote[imports]{}", success=False)
        self.assertEqual(snippets, [])
        self.assertIn("No import lines found", output)

    @unittest.skipUnless(shutil.which("lean"), "Lean is not installed")
    def test_representative_fixtures_are_valid_lean(self):
        with tempfile.TemporaryDirectory(prefix="leanquote-valid-fixtures-") as directory:
            work = Path(directory)
            for name, content in [
                ("Namespaces", NAMESPACES), ("Comments", COMMENTS),
                ("Metadata", METADATA), ("Proofs", PROOFS), ("Imports", IMPORTS),
                ("Interpolation", INTERPOLATION), ("EscapedNames", ESCAPED_NAMES),
                ("MultilineImports", MULTILINE_IMPORTS),
            ]:
                with self.subTest(fixture=name):
                    filename = name + ".lean"
                    (work / filename).write_text(content, encoding="utf-8")
                    self.check_lean(work, filename, olean=True)


if __name__ == "__main__":
    unittest.main()
