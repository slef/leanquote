"""Check resolved tcolorbox colors, option scope, and verification overlays."""

import re

from tex_support import TexTestCase


FILES = {"A.lean": "def value : Nat := 1\n"}
PREAMBLE = r"""
\leanquotesetup{file=A.lean,box=true,verify=false}
\tcbset{before upper={
  \convertcolorspec{named}{tcbcolback}{rgb}\BackRGB
  \convertcolorspec{named}{tcbcolframe}{rgb}\FrameRGB
  \typeout{LEANQUOTE-COLORS:\BackRGB;\FrameRGB}
}}
"""
GRAY = ((0.97, 0.97, 0.97), (0.55, 0.55, 0.55))
BLUE = ((0.97, 0.97, 1.0), (0.5, 0.5, 1.0))


class BoxOptionsTests(TexTestCase):
    def test_hypertarget(self):
        _, log = self.compile_tex(FILES, r"""
\hyperlink{first}{First quote}\newpage
\leanquote[hypertarget=first,link=false]{value}
\leanquote[hypertarget=second,link=box,sourceurl=https://x/]{value}
\leanquote{value}
""", preamble=PREAMBLE + r"""
\usepackage{hyperref}
\let\originaltarget\hypertarget
\renewcommand\hypertarget[2]{\typeout{DEST:#1}\originaltarget{#1}{#2}}
""")
        self.assertEqual(log.count("DEST:first"), 1)
        self.assertEqual(log.count("DEST:second"), 1)

    def test_hypertarget_requires_box_and_hyperref(self):
        for box, package in [("true", ""), ("false", r"\usepackage{hyperref}")]:
            _, log = self.compile_tex(FILES,
                r"\leanquote[file=A.lean,hypertarget=here,box=" + box + "]{value}",
                preamble=package, success=False)
            self.assertIn("hypertarget requires", log)

    def assert_colors(self, output, expected):
        actual = [
            tuple(tuple(float(component) for component in color.split(","))
                  for color in pair)
            for pair in re.findall(r"LEANQUOTE-COLORS:([\d.,]+);([\d.,]+)", output)
        ]
        self.assertEqual(len(actual), len(expected), output[-3000:])
        for actual_pair, expected_pair in zip(actual, expected):
            for actual_color, expected_color in zip(actual_pair, expected_pair):
                for actual_value, expected_value in zip(actual_color, expected_color):
                    self.assertAlmostEqual(actual_value, expected_value, delta=0.0001)

    def test_defaults_and_named_colors(self):
        _, output = self.compile_tex(FILES, r"""
\leanquote{value}
\definecolor{paper}{RGB}{245,250,255}
\definecolor{edge}{RGB}{32,64,128}
\leanquote[boxback=paper,boxframe=edge]{value}
\leanquote{value}
""", preamble=PREAMBLE)
        self.assert_colors(output, [
            GRAY, ((245/255, 250/255, 1), (32/255, 64/255, 128/255)), GRAY,
        ])

    def test_setup_per_quote_and_group_scope(self):
        _, output = self.compile_tex(FILES, r"""
\leanquote{value}
\leanquote[boxback=green!3]{value}
\leanquote{value}
\leanquote[boxframe=black]{value}
{\leanquotesetup{boxback=yellow!10,boxframe=green!50}\leanquote{value}}
\leanquote{value}
""", preamble=PREAMBLE + r"\leanquotesetup{boxback=blue!3,boxframe=blue!50}")
        self.assert_colors(output, [
            BLUE, ((0.97, 1, 0.97), BLUE[1]), BLUE,
            (BLUE[0], (0, 0, 0)), ((1, 1, 0.9), (0.5, 1, 0.5)), BLUE,
        ])

    def test_box_false_accepts_colors_without_creating_a_box(self):
        snippets, output = self.compile_tex(
            FILES, r"\leanquote[box=false,boxback=blue!3,boxframe=blue!50]{value}",
            preamble=PREAMBLE,
        )
        self.assertEqual(snippets, [FILES["A.lean"].strip()])
        self.assert_colors(output, [])

    def test_logo_selection_and_suffix(self):
        # Record the image choices. The extracted example uses the real PDF.
        _, output = self.compile_tex(FILES, r"""
\leanquote{value}
\leanquotesetup{logo=\Logo}
\def\Logo{lean}
\leanquote{value}
\leanquote[logo=]{value}
\leanquote[box=false]{value}
\leanquote[logo=A.lean]{value}
\renewcommand{\leanquotelogomark}{\typeout{LEANQUOTE-SUFFIX}}
\leanquote{value}
\def\Logo{A.lean}
\leanquote{value}
""", preamble=PREAMBLE + r"""
\typeout{LEANQUOTE-DEFAULT:[\leanquotelogomark]}
\RenewDocumentCommand\includegraphics{O{} m}{\typeout{LEANQUOTE-IMAGE:#2}\rule{8mm}{3mm}}
""")
        self.assertIn("LEANQUOTE-DEFAULT:[]", output)
        self.assertEqual(re.findall(r"LEANQUOTE-IMAGE:(\S+)", output),
                         ["leanquote-logo.pdf", "A.lean"] * 2)
        self.assertEqual(output.count("LEANQUOTE-SUFFIX"), 2)

    def test_logo_and_verification_badge_with_custom_colors(self):
        _, output = self.compile_tex(FILES, r"""
\leanquotesetup{verify=true,boxback=blue!3,boxframe=blue!50}
\leanquote{value}
\leanquote[logo=lean]{value}
\leanquote[logo=A.lean]{value}
""", preamble=PREAMBLE + r"""
\RenewDocumentCommand\includegraphics{O{} m}{\typeout{LEANQUOTE-LOGO}\rule{8mm}{3mm}}
\let\OriginalBadge\leanquotebadge
\renewcommand{\leanquotebadge}[1]{\typeout{LEANQUOTE-BOX-BADGE:#1}\OriginalBadge{#1}}
""")
        self.assert_colors(output, [BLUE] * 3)
        self.assertEqual(output.count("LEANQUOTE-LOGO"), 2)
        self.assertEqual(output.count("LEANQUOTE-BOX-BADGE:UNVERIFIED"), 3)
