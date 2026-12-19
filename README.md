# leanquote

Typeset Lean declarations in a LaTeX paper **by name**, read directly from the Lean source
at LaTeX compile time.

```latex
\usepackage{leanquote}
\leanquotesetup{file=Abstract.lean}
...
$P$ \emph{tiles} $\mathbb{Z}^3$ if some set $T$ of translations puts every point in exactly
one translate $t + P$:
\leanquote{Tiles}
```

The prose stays in the paper, written as usual; the code is never retyped or pasted. If a name
is misspelled, LaTeX stops with an error. If an automatically selected export is stale,
LaTeX warns and reads the current source instead. An explicitly selected export is a snapshot;
if its source has changed, the quote is marked UNVERIFIED.

It was written for papers that present a short, human-readable `Abstract.lean` (definitions and
main theorem statements of a formalization, proved through a bridge to the full development),
and can quote other Lean 4 files too; unusual layouts need the optional exporter.

## Usage

Put `latex/leanquote.sty` where LaTeX can find it (next to your paper or in `TEXINPUTS`).
For the optional Lean logo, put `latex/leanquote-logo.pdf` there too.

```latex
\usepackage{leanquote}
\leanquotesetup{project=../lean/}           % root of your Lake project
...
\leanquotesetup{file=TranslationTiling/Abstract.lean} % default file for following quotes
\leanquote{Point, Prototile}
\leanquote[doc]{Tiles}                      % with its doc comment
\leanquote[proof=false]{main_theorem}       % request statement-only output when safe
\leanquote[file=Other/File.lean]{foo}       % one-off quote from another file
\leanquote[imports]{Point, Prototile}      % imports, then declarations in one listing
\leanquote[imports]{}                     % only the import block of the current file
\leanquote[imports,file=Other/File.lean]{} % imports from another file
```

These are the two main commands: `\leanquotesetup{options}` sets defaults for following
quotes, and `\leanquote[options]{names}` quotes declarations from the selected file.
Setup works in the preamble and follows normal TeX group scope. A per-call `file=...`
selects a file without changing the default, and works without preceding setup.
A file must be supplied by one of these methods.
With `project=../lean/`, `.lean` paths are relative to that directory; include its trailing
slash. Without `project`, paths are relative to the LaTeX working directory. Explicit
`.leanquote` paths and the `olean`, `source`, and `logo` options are used as supplied,
without a `project` prefix.
Path options accept expandable macros, evaluated when each quote runs; for example,
`\leanquotesetup{file=\LeanFile}` can refer to a macro defined or changed later.

With `proof=false`, current exports supply Lean-derived theorem and lemma statements, preserving
the author's notation and parameter defaults. Without an export, or with an older export,
LaTeX can hide `by` proofs, single references, and simple applications such as
`:= AbstractBridge.foo d hd`. Statements may use unparenthesized `fun` or `λ`.
Top-level constructs such as `let`, `do`, or `fun | ...` in the statement still trigger a
warning and keep the full declaration. So do equation and `where` proofs, proofs with
further assignments or branches, and ambiguous term proofs.
An exported theorem with no prepared statement also stays complete.
This warning does not change verification marks; definitions always keep their bodies.

The Boolean `imports` option prepends the import block once, before the named declarations,
in the same listing. `\leanquote[imports]{}` quotes only that block: the `module`, `prelude`, and
`[public|private|meta] import` commands at the top of the file, with comments omitted and
spacing normalized. A declaration following an import on the same line is excluded.
It defaults to false; bare `imports` means `imports=true`. An enabled setup default can
be overridden with `imports=false` for one quote. Names such as `import` and `imports`
remain ordinary declaration lookups.

Each LaTeX run indexes each file once. If you regenerate Lean sources, exports,
or build artifacts during a run, rerun LaTeX to pick up the changes.

### Source locations

**Line numbers and source links are both off by default.** Enable either
independently, for one quote or with `\leanquotesetup`.

- `numbers=left` or `numbers=right` shows original source lines. Use
  `numbers=none` to hide them. Customize the appearance with listings options
  such as `numberstyle=\scriptsize` and `numbersep=1em`. Numbers enabled
  by a custom listings style or `\lstset` also use source positions.
  Negative `stepnumber` values are unsupported in quotes.
- Use `\leanquote[highlight={145-148,153}]{Facet}` to shade selected
  source lines, even with numbers hidden. Set `highlightcolor=blue!10`
  to change the default pale yellow. Hidden lines stay hidden.
- Load `hyperref` and set `sourceurl` or `repository` to enable links.
  By default (`link=auto`), each visible number links to its line and the
  logo links to the first declaration. Neither is added automatically.
- Choose `link=logo`, `link=numbers` or `link={logo,numbers}` to select
  targets. With `link=box`, each page of the box links to the full span
  from the earliest to the latest selected line, including gaps. This
  requires `box=true` and excludes separate logo and number links.
  Use `link=false` to disable links and `link=true` to restore automatic links.

To link **within the PDF**, load `hyperref` and give the box a unique
destination. This works independently of source links, even with `link=false`.

```latex
See \hyperlink{facet-def}{the definition below}.
\leanquote[hypertarget=facet-def]{Facet}
```

Compile this example from the bundled `example/` directory with
`leanquote.sty` and `leanquote-logo.pdf` on the TeX search path.

```latex
\documentclass{article}
\usepackage[T1]{fontenc}
\usepackage{hyperref}
\usepackage{leanquote}
\newcommand{\revision}{e822177adc5e55ea1b0c17d81f69f61f628f615f}
\leanquotesetup{
  file=TranslationTiling/Abstract.lean,
  sourceurl=https://github.com/slef/leanquote/blob/\revision/example/,
  numbers=left, logo=lean
}
\begin{document}
\leanquote{Point, Adjacent}
\leanquote[numbers=none,link=false]{Prototile}
\leanquotetrademark
\end{document}
```

In the first box, click **22, 28 or 29** to open that exact line. The logo
links to the first declaration (`Point`). The second box omits both numbers
and links. The next quote inherits the setup again. Setting `sourceurl`
alone adds nothing to the page. Try `\leanquote[link=box]{Point}` for a
larger click target.

For your paper, replace `sourceurl` with the GitHub URL of your source root,
including the trailing slash. Pin the revision for publication. Leanquote
appends the file path and a fragment such as `#L28`. Use a repository-relative
`file` and set `project` to the local root. With an export, the recorded source
path is used. You choose and check the revision for manual links.

**Automatic revision links require an export.** Instead of `sourceurl`, use
`\leanquotesetup{repository=https://github.com/OWNER/REPO}`.
The exporter records the Git commit and repository-relative path, including
any subdirectory containing the Lean project. If the exported file differs
from the committed copy or Git metadata is unavailable, leanquote warns and
omits the link. This check covers only the quoted file. Make sure the commit
is published. TeX never runs Git. The last URL option wins.

**Inline references** use the current file and require an unambiguous name.
They work without a URL and become links when one is configured, unless
`link=false`. For example,

```latex
See \leanquoteref{Point} (line \leanquotelineref{Point}) and
\leanquoteref[the adjacency relation]{Adjacent} (lines \leanquotelineref{Adjacent}).
```

This prints a single line number or a range such as 28–29. With a recent
export, `Lean~\leanquoteversion` prints the Lean version used for that export.
For a committed source snapshot, `\leanquotecommit` prints eight hexadecimal
digits and `\leanquotecommit*` prints the full hash. Both link to the commit
when `repository` is configured and links are enabled. Missing or mismatched
Git metadata causes an error when you explicitly request the hash.

Override the file locally in either reference command. Use `text` for
custom wording when also specifying a file.

```latex
See \leanquoteref[file=Geometry.lean,text={the facet definition}]{Facet}
(lines \leanquotelineref[file=Geometry.lean]{Facet}).
```

#### Selecting a passage

```latex
\leanquote[line=29]{}                  % the declaration Adjacent
\leanquote[lines=22-29]{}              % exactly these eight lines
\leanquote[lines={22,28-29}]{}         % skip the intervening lines
\leanquote[from=Point,to=Adjacent]{}   % also includes Prototile
```

Use one selector with an empty name list and `imports=false`. `line` takes
the first enclosing named declaration in source order. Named endpoints must
be unambiguous and in source order. `lines` and `from`/`to` keep the entire
passage, including blank lines, comments, marker lines and proofs. They ignore
`proof=false`, `doc` and `fielddoc`. Ordinary named quotes still honor them.
Mix single lines and ranges in increasing order without overlaps. A gap appears as
an unnumbered `-- ...` line. Verification checks each continuous passage
separately, ignoring omitted declarations.

| Feature | Direct Lean source | Current export |
|---|---|---|
| Line numbers, links and selectors | Yes | Yes |
| Declaration boundaries | Inferred from layout | Reported by Lean |
| Axiom checks for covered passages | No | Yes |

Ambiguity warnings list candidate names and locations. Regenerate older
exports with `leanquote-export` to enable all location features.
Numbering and highlighting named declarations require direct source or a
current export. Use `lines` in place of the unsupported listings options
`firstline`, `lastline`, `linerange` and `emptylines` to preserve source
positions. These restrictions also apply to custom listings styles used by
`\leanquote`.

### Quoting context and custom snippets

Each lookup below quotes the whole command, including continuation lines.
You can combine names, as in `\leanquote{universe.u,open.Set,variable.P}`.

| Lean command | Names for `\leanquote` |
|---|---|
| `variable {P Q : Set Space} (h : P ⊆ Q)` | `variable.P`, `variable.Q`, `variable.h` |
| `variable [inst : Inhabited α] [C α]` | `variable.inst`, `variable.C` |
| `universe u v` | `universe.u`, `universe.v` |
| `open Set Real` or `open scoped Topology` | `open.Set`, `open.Real` or `open.Topology` |
| `include M N` or `omit M N` | `include.M`, `include.N` or `omit.M`, `omit.N` |
| `instance {P : Set Space} : SetLike (Facet P) Space := ...` | `instance.SetLike` |
| `local notation "𝓟" => ...` or `infixl:65 " ⊕ " => ...` | `notation.𝓟` or `notation.⊕` |

Qualify names with the enclosing namespace, e.g. `Demo.variable.P`, to
disambiguate. Ordinary declarations take precedence. Anonymous instances need
simple binders and an unqualified target class. Notation lookup supports a
single quoted literal for `notation`, `infix`, `infixl`, `infixr`, `prefix` and
`postfix`, including `local` and `scoped` forms.

A standalone `open … in`, `open scoped … in`, `include … in`, `omit … in` or
`set_option … in` line stays with the declaration that follows it.

For other syntax or repeated names, label the next command or a region in Lean.
Put markers and command starts in column one and indent continuation lines.
Regions cannot nest. Marker lines are omitted.

```lean
-- leanquote-begin: setup
open Set
variable {P : Set Space}
-- leanquote-end: setup

-- leanquote: motivatingExample
example (n : Nat) : n + 0 = n := by
  simp
```

Use `\leanquote{setup}` or `\leanquote{motivatingExample}`. With an export,
these selections and context names use the embedded source snapshot. Use the ordinary declaration name for a prepared theorem statement.

### Declaration lookup and verification

`doc` controls the leading declaration comment. `fielddoc=false` also lets
you omit indented `/-- ... -/` comments on their own lines inside declarations,
including structure fields. It defaults to `true`.

No step on the Lean side beyond your usual `lake build`; LaTeX does not run Lean or require
shell escape:

- **Finding a declaration.** It starts at its `def`/`theorem`/`abbrev`/... line in column 0
  (with any attribute lines, and the doc comment if `doc` is set), and continues while lines are
  blank, indented, or start with `|`, `termination_by`, `decreasing_by` or `deriving`. This
  matches the standard Lean layout, including `class inductive` declarations.
  Names may be short (`Tiles`) or qualified (`TranslationTiling.Abstract.Tiles`); a
  qualified name matches a declaration inside the corresponding `namespace`. The requested name
  must be the full name or a dotted suffix of it, including escaped components such as
  `«A B».foo`. Nested comments and strings are skipped when
  finding declarations; bracketed terms (including syntax quotations) stay with their enclosing
  declaration. Namespace/section scope is tracked. An unknown name is an error,
  an ambiguous short name a warning, with the first match used. With
  `verify=strict`, ambiguous names are errors too.
- **What has Lean checked?** Quotes get a red mark in the corner of their box
  (and a warning in the log) when they are not known to be fully checked:
  - **UNVERIFIED**: the `.lean` file is newer than its compiled `.olean`, or its last `lake build`
    failed; an export's source/build is stale or its verification metadata is missing;
    with `verify=true`, also when there is no compiled file;
  - **USES SORRY**: the declaration depends on `sorry`, anywhere in its dependencies (needs an export);
  - **SORRY IN FILE**: Lake's build log reports a `sorry` in the file (without an export);
  - **EXTRA AXIOMS**: the declaration depends on axioms beyond `propext`, `Classical.choice`,
    `Quot.sound`, e.g. via `native_decide` (needs an export).
  - **SOURCE ONLY** flags anonymous instances, labeled snippets and regions
    without axiom information when checking an export’s axioms or using
    `verify=true`. Plain source quotes under `verify=auto` never get this mark.
    Imports, variables, universes, `open`, `include`, `omit`, notation and the
    diagnostic commands `#check`, `#print`, `#reduce` and `#eval` are exempt,
    even when labeled. Put commands on separate lines. A second command on
    the same line can invalidate the exemption. A region is exempt if it
    contains only these commands, comments and blank lines. With v4,
    labels, regions and passages also
    use the axiom lists of fully contained declarations. An incomplete
    declaration or unexplained code keeps the mark. Stronger warnings such
    as **USES SORRY** take priority.

  When a compiled file is available, its timestamp is compared with the source. A current v2–v4
  export also checks axiom dependencies against its recorded Lake build fingerprint; rebuilding
  an imported proof invalidates that fingerprint even if the quoted source is unchanged.
  Automatic exports supply build paths only when their recorded source path identifies the
  selected file; unrelated sidecars are ignored.
  Without an export, a `sorry` in an imported file is not seen.
  `verify=false` disables verification marks and axiom/build checks.

### Publication checks and log summary

For CI with a local Lean build, regenerate exports and compile with
`-halt-on-error` and the following setup.

```latex
\leanquotesetup{export=required,verify=strict,summary=full}
```

- `export=auto` (default) uses a matching current export if available and
  otherwise reads the Lean source. `export=never` skips automatic discovery.
  An explicitly selected `.leanquote` file still opens.
- `export=required` rejects missing, stale or unrelated exports even with
  `verify=false`. A portable explicit export works without a local source.
- `verify=strict` applies the checks of `verify=true` and turns badges and
  ambiguous names into errors. By itself it still permits source-only
  lookup. Pair it with `export=required` to require declaration-level data.
- `allowaxioms={MyProject.assumption,Other.fact}` accepts exactly those
  additional fully qualified axiom names. The list replaces any inherited
  list for that quote. Clear it with `allowaxioms={}`. It cannot excuse
  `sorryAx`. Allowed dependencies are identified in the summary. At the end
  of the run, leanquote warns about unused document-wide allowances if it
  checked at least one current axiom list under that setting. Per-quote and
  group-local lists are excluded. This warning is independent of `summary`.

`summary=auto` prints per-file results at the end of the log, including
Lean and Git metadata when available. For example,

```text
leanquote summary: quotes 2, declarations 3 (2 unique), files 1
 Geometry.leanquote (export)
 axiom checks passed: 2, warnings: 1
 Quote 2: Geometry.main -- USES SORRY
```

`summary=full` lists each item with its original lines when available, e.g.
`Quote 1: Geometry.main (42-48) -- axiom check passed`. `summary=false`
excludes quotes from the summary without changing verification or warnings.
Counts distinguish declaration occurrences from unique declarations within
each input. Complete declarations in exported passages count individually.
Context commands and uncovered snippets have separate results. A current
compiled source without export data counts as a build check only. Disabled
checks and missing builds in source-only auto mode count as unchecked.
Inline references do not count as quotes.

### Publishing: arXiv, CI, Overleaf

ArXiv.org, CI builds and online editors compile the LaTeX themselves, usually without building Lean.
Include the `.lean` files and `leanquote.sty` in the upload. If you use `logo=lean`,
include `leanquote-logo.pdf` alongside `leanquote.sty`.

Without compiled files or exports,
the default `verify=auto` does not mark quotes UNVERIFIED. Do the check where Lean is built:
run `lake build`, compile the paper locally, check for leanquote warnings and UNVERIFIED marks,
then upload. Use the publication checks above when CI also builds Lean and generates exports.
Portable exports can still report USES SORRY or EXTRA AXIOMS without a local Lean build.

### Optional: Lean-derived exports with `leanquote-export`

If you want Lean itself to say where each declaration starts and ends, run, from the root of the
Lake project:

```sh
path/to/leanquote/leanquote-export TranslationTiling.Abstract [MORE.Modules ...]
```

This builds each module and writes `.lake/build/leanquote/TranslationTiling/Abstract.leanquote`
(inside the build directory, so not tracked by git). From then on, `\leanquote` finds it
automatically and uses Lean's exact declaration ranges, and the axioms each declaration depends
on (for the USES SORRY and EXTRA AXIOMS marks); nothing else changes in the paper.
The exporter asks Lake for the actual source and compiled-file paths, including custom source
directories. It records the build fingerprint as well as the source text.
The v2–v4 formats reject control characters in metadata (including names and paths),
whitespace inside axiom names, and bare carriage returns in source. LF and CRLF are supported.
Source and export reads preserve trailing spaces, including inside multiline strings;
space-only source changes invalidate snapshots. Regenerate older exports whose snapshots
discarded trailing spaces.
If `Abstract.lean` is edited after the export, LaTeX warns and reads the `.lean` file
directly, so quotes of a `.lean` file show its current code. An export placed next to the
`.lean` file (`Abstract.leanquote`) is also found. An export can be given explicitly as
`\leanquote[file=Abstract.leanquote]{...}`. An explicit export deliberately shows its recorded
snapshot. With verification enabled, changed source or a different local build produces
an UNVERIFIED mark. With no local build, `verify=auto` can use a v2–v4 snapshot's recorded
axioms; `verify=true` marks it unverified.

The exporter writes v4. Each declaration records its full `@@range` and
name `@@selection` as start line, start column, end line and end column.
Lines start at 1, columns count Unicode code points from 0 and the end is
exclusive. `@@whole` records that the declaration occupies its boundary
lines apart from whitespace or a trailing line comment. Only these entries
can establish full line coverage. When syntax replay finds several commands
on one line, `@@mixed` records those line numbers so a context command cannot
hide a declaration. Earlier exports keep their previous
verification behavior for labeled snippets and regions.

Older v1 exports remain readable but are marked UNVERIFIED until regenerated.
Older v2 exports keep their provenance checks and use conservative LaTeX proof hiding.
Nothing is added to your Lean project.
The exporter requires modules configured in a Lake `lean_lib`, with source and build
paths inside the project. Its output directory mirrors each module's actual source path.

Generating statement views runs an additional, isolated Lean frontend pass. It respects
local notation and command scopes, and can repeat `#eval` and other compile-time effects.
Use `leanquote-export --no-statements MODULE [MODULE ...]` to skip this pass. The export
still contains full source, exact ranges, and axiom data; `proof=false` retains full theorems
and warns. `--statements` explicitly enables collection (the default).

For an explicit export, `root=../lean/` prefixes the source path recorded in the export;
`source=../lean/Other.lean` overrides it with a complete path. Compiled artifact paths
recorded in the export are relative to `project`, or to `root` if `project` is unset.
These options locate files for verification; they do not change the snapshot shown.

## Options

Set per quote (`\leanquote[doc]{...}`), or set defaults for the document or current group
with `\leanquotesetup{...}`. Per-call options override defaults for that quote only.

| Option | Default | Meaning |
|---|---|---|
| `file=<path>` | current file | select the file to quote; per-call overrides leave the default unchanged |
| `doc` | false | also show each declaration's doc comment |
| `hypertarget` | empty | destination for `\hyperlink` (requires `hyperref` and `box=true`) |
| `numbers` | none | show source numbers on the left or right |
| `highlight` | empty | shade source lines, e.g. `{12,15-18}` |
| `highlightcolor` | `yellow!25` | background color of highlighted lines |
| `line` | empty | select a declaration by physical line |
| `lines` | empty | select inclusive ranges such as `{42-57,63-68}` |
| `from`, `to` | empty | select a continuous passage by endpoint names |
| `sourceurl`, `repository` | empty | manual URL prefix or GitHub repository URL for pinned export links |
| `link` | auto | select visible link targets, the whole box, or disable links |
| `imports` | false | prepend the import block once; an empty name list quotes only imports |
| `proof` | true | request statement-only theorem/lemma output with `proof=false`; keep complete text and warn when unsafe or unavailable; definitions keep their bodies |
| `box` | true | put the listing in a light box (`leanquotebox`) |
| `boxback=<color>` | `black!3` | background color of the box |
| `boxframe=<color>` | `black!45` | border color of the box and logo outline |
| `logo=lean` or `logo=<file>` | none | bundled Lean logo or custom image in the box's top-right corner |
| `style=<name>` | `leanquote` | listings style; the default handles common Lean Unicode on all three engines |
| `basicstyle=<commands>` | from style | font commands for the code; overrides the selected listings style's font |
| `stringstyle=<commands>` | from style | font/color commands for string and character literals; default `\color{leanquotestring}` |
| `project=<dir>/` | empty | root of the Lake project; `.lean` paths are relative to it |
| `olean=<file>` | | the compiled file to compare with, if not at the standard place |
| `export` | auto | automatic discovery, `required` or `never` |
| `allowaxioms` | empty | exact additional axiom names to accept |
| `summary` | auto | compact log, `full` or `false` |
| `verify=<mode>` | `auto` | `auto` checks available metadata, `true` also marks missing builds, `strict` turns badges into errors, `false` disables verification (old name `check`) |
| `root=<dir>/` | empty | prefix for an explicit export's recorded source path |
| `source=<path>` | from export | complete source path overriding an explicit export's recorded path |
| any other key | | passed to listings (e.g. `numbersep=1em`); setup settings follow the same group scope |

## Lean listing format

### Code font

`basicstyle` is a listings option forwarded by leanquote. The default `leanquote` style
uses `\ttfamily\small`. Include both the font family and size when overriding it:

```latex
\leanquotesetup{basicstyle=\ttfamily\footnotesize} % default for following quotes
\leanquote[basicstyle=\ttfamily\small]{Tiles}     % override for one quote
```

For an explicit point size, use `\ttfamily\fontsize{9.5}{11.5}\selectfont`;
the arguments specify font size and baseline spacing. The manual uses this setting
to fit its long example lines.

### Boxes and logos

Boxes can split across pages by default. Use `\leanquote[breakable=false]{Tiles}`
to keep a short quote together, or set `\leanquotesetup{breakable=false}` and
enable `breakable` on longer quotes. This setting applies only to boxed listings.

With `box=true` (the default), set the background with `boxback` and the border with
`boxframe`. Both accept xcolor names and expressions such as `blue!3`:

```latex
\leanquotesetup{boxback=blue!3,boxframe=blue!50}
\leanquote[boxback=green!3,boxframe=green!50]{Tiles}
```

Setup sets the defaults for later quotes in the current TeX group. Per-call settings
affect only that quote, so no surrounding group is needed. These options apply to
leanquote boxes; other tcolorboxes keep their own settings. `boxframe` also sets the
logo outline color; verification badges retain their red background.

Use `\leanquotesetup{logo=lean}` to show the official Lean logo in the top-right
corner of each box. Include `\leanquotetrademark` once per paper, for example in
the acknowledgments. It prints “Lean and the Lean logo are trademarks of Lean FRO.”
On November 5, 2026, Lean FRO approved this use without a ™ on each box.
For other uses, see the [Lean trademark policy](https://lean-lang.org/trademark-policy/).

Use `logo=<file>` for a custom image or `logo=` to turn off a logo set earlier.
The command `\leanquotelogomark` follows the image and is empty by default.

### Syntax highlighting and Unicode

The default style colors keywords (blue), sorts and common Lean/Mathlib types such as `Nat`,
`Fin`, `Set`, `List`, `Finset`, `Real` (green), common tactics (purple) and `sorry` (red). A word right after a dot is not colored, so `Set`
is green in `Set.univ` but import paths like `Mathlib.MeasureTheory.Measure.Lebesgue.Basic` stay
plain. Add your own types with `\leanquotesetup{morekeywords=[2]{Prototile, Point}}` (`[3]` for tactics);
the colors are `leanquotekeyword`, `leanquotetype` and `leanquotetactic`.
Strings and character literals use the brown `leanquotestring` color. Raw strings,
interpolation expressions, nested comments, and escaped identifiers are recognized separately.
Known interpolators such as `s!` and `m!` are distinguished from ordinary functions ending in `!`.
Change the literal style with `\leanquotesetup{stringstyle=\color{brown}}`, or use
`stringstyle={}` for plain literals. Set `showstringspaces=true` to mark spaces
inside literals. These settings can also be passed to one quote.

Comments default to upright gray text so fonts without italics, such as
Inconsolata, work without font substitutions. With an italic code font, use
`\leanquotesetup{commentstyle=\itshape\color{black!60}}`.

The default style includes Lean symbols such as ℝ, ↑, ⇑, ↪, ′, −, curly
quotes, and 𝓟. Add or override a single character in the preamble with a
math-mode replacement on pdfLaTeX, LuaLaTeX, or XeLaTeX.

```latex
\leanquoteaddunicode{𝒟}{\mathcal{D}}
\leanquoteaddunicode{𝓟}{\boldsymbol{\mathcal{P}}}
```

The other built-in mappings stay active. The raw `listings` option
`literate=` replaces the whole table on pdfLaTeX.

## Texlish

[Texlish](https://texlish.org) passes LaTeX commands through, so `::use leanquote` works as is,
and the one-argument forms read naturally:

```
\leanquotesetup: file=Abstract.lean
\leanquote: main_theorem
```

(With an option, use braces: `\leanquote[doc]{main_theorem}`; Texlish's colon form does not
take an optional argument.)
Use `\leanquote[imports]{}` for imports only.

## Example

`example/example.tex` quotes the Lean formalization from Erik D. Demaine and
Stefan Langerman, [*Tiling 3D Space by (Translates of) a Single Polycube is
Undecidable*](https://arxiv.org/abs/2610.12392). The bundled source and export
use [Abstract.lean at commit 7d45c78](https://github.com/edemaine/translation-tiling-paper/blob/7d45c7871eef046948d9b8d20671ad0b7de55878/lean/TranslationTiling/Abstract.lean)
from the [paper repository](https://github.com/edemaine/translation-tiling-paper).
To regenerate the export, run `leanquote-export TranslationTiling.Abstract`
from that revision's `lean/` directory and copy the result from
`.lake/build/leanquote/TranslationTiling/Abstract.leanquote` to `example/`.

Compile the bundled example with

```sh
cd example && TEXINPUTS=../latex: pdflatex example.tex
```

## What is and is not guaranteed

- Quotes of a `.lean` file show its current text, using layout rules unless an up-to-date export
  supplies exact boundaries. Explicit `.leanquote` inputs show snapshots, with a warning and
  UNVERIFIED mark when a changed source or local build is detected.
  Source-only lookup and proof hiding remain heuristics; build marks describe the file/build
  status and do not certify the extraction itself.
- Local build checks rely on file timestamps and Lake's recorded build fingerprints; they are
  not a substitute for running `lake build`. Without build artifacts, `verify=auto` cannot
  establish the status of a local build; use `verify=true` to mark this case.
  LaTeX never compiles Lean itself.
- Quotes work in figure bodies, ordinary macro arguments, and footnotes; this does not imply
  support for complete listings in moving arguments such as caption or heading text.

Leanquote renders quotes in memory without writing temporary `.lean` files.

Tested with pdfLaTeX, LuaLaTeX and XeLaTeX from TeX Live 2025, and with Lean v4.26.0,
v4.29.1, v4.31.0 and v4.35.0 (exporter).

## Documentation

Download the manual PDF from [GitHub releases](https://github.com/slef/leanquote/releases),
or find it at `doc/leanquote-doc.pdf` in the CTAN archive.
The manual PDF is a build artifact. The logo PDF is included in Git for use by LaTeX.

## Development and releases

From a Git checkout or an extracted CTAN archive, `./make-ctan.sh` builds the manual
from `doc/leanquote-doc.tex` and writes `leanquote.zip`. It requires a POSIX shell
(Cygwin on Windows), pdfLaTeX, zip and unzip.

The upstream SVG relies on the renderer to set the stroke and fill. To regenerate
the bundled PDF with Inkscape 1.4.4, apply the style to the input stream only.

```sh
sed 's/<svg /<svg fill="none" stroke="#000" stroke-width="6" /' latex/leanquote-logo.svg |
  SOURCE_DATE_EPOCH=1797465600 inkscape --pipe --export-area-page --export-filename=latex/leanquote-logo.pdf
```

From a Git checkout, run all regression tests with:

```sh
python3 -m unittest discover -s tests -v
```

Tests require Python 3, the packaging tools above, and Lean/Lake via elan for exporter
tests. The pdfLaTeX font test uses Libertine, newtxmath, and Inconsolata
(`texlive-fonts-extra` on Ubuntu). Set `LEANQUOTE_TEX_ENGINE=lualatex` or
`LEANQUOTE_TEX_ENGINE=xelatex` to test with `unicode-math` instead.
The manual still requires pdfLaTeX. Set `ELAN_TOOLCHAIN`
to select a Lean version, for example `leanprover/lean4:v4.35.0`.

CI runs discovered tests under all three TeX engines and Lean v4.28.0/v4.35.0, including
source-only packaging and the extracted example. Each run uploads the built manual PDF
and CTAN ZIP as the `leanquote-distribution` artifact. Publishing a GitHub release runs
the same checks and attaches both files to that release using the built-in GitHub token.

## Related tools

As far as we know, no other tool quotes Lean declarations by name in an ordinary LaTeX document
or checks quoted code against the compiled module. Related work (details in the manual):

- **Marker-based inclusion in LaTeX:** [catchfilebetweentags](https://ctan.org/pkg/catchfilebetweentags),
  [listings](https://ctan.org/pkg/listings) line ranges, [piton](https://ctan.org/pkg/piton),
  [tagsnip](https://ctan.org/pkg/tagsnip), [minted](https://ctan.org/pkg/minted) `rangeregex`
  (with Pygments' Lean 4 lexer). Any language; markers or patterns in the source.
- **Lean-native documents:** [Verso](https://github.com/leanprover/verso) and
  [SubVerso](https://github.com/leanprover/subverso) include anchored Lean code in documents
  written in Verso, with Lean's highlighting and mismatch errors.
- **Blueprints:** [leanblueprint](https://github.com/PatrickMassot/leanblueprint) (`\lean{}`,
  `checkdecls`) and [LeanArchitect](https://github.com/hanwenzhu/LeanArchitect) link LaTeX and
  Lean by name without quoting code; they combine with leanquote.
- **Other proof assistants:** Isabelle document preparation and
  [cartouches](https://github.com/astahfrom/cartouches), Agda's LaTeX backend,
  [Alectryon](https://github.com/cpitclaudel/alectryon).
- **Lean listings style:** [`lstlean.tex`](https://github.com/leanprover/lean4/blob/master/doc/latex/lstlean.tex).
- The need was raised on the Lean Zulip by Eric Wieser in 2022
  ([MathemaTeX](https://leanprover-community.github.io/archive/stream/113488-general/topic/MathemaTeX.html)).

## Acknowledgments

The package and its documentation were produced with the help of Claude Opus 5.5 (Anthropic)
and GPT 6.1 Sol (OpenAI), working under the authors' direction.

## License

The leanquote code and documentation use the [MIT License](LICENSE).

The [Lean logo SVG](latex/leanquote-logo.svg) and its [PDF rendering](latex/leanquote-logo.pdf)
use the [Apache License 2.0](LICENSE-Apache-2.0.txt). The SVG is an unmodified copy of
[`lean-logo-main.svg` from `leanprover/verso-web-components`](https://github.com/leanprover/verso-web-components/blob/d0bd96e80092f443bf79bbfea64f4ef7f02b237d/static/svg/lean-logo-main.svg).
The PDF uses a black stroke of width 6 and no fill.
Lean FRO separately approved bundling the logo and using it as described in
[Boxes and logos](#boxes-and-logos).
