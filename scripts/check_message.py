#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Check a commit message or PR description against the commit-pr-messages rules.

Usage:
    check_message.py commit FILE          (FILE may be "-" for stdin)
    check_message.py commit --rev REV     (message of an existing commit)
    check_message.py pr FILE

Exit status 1 if there are errors. Warnings are heuristics.
"""

import argparse
import re
import subprocess
import sys
import unicodedata

SUBJECT_TARGET = 50
SUBJECT_MAX = 72
BODY_MAX = 72

# CamelCase words that are names of things, not code
CAMEL_ALLOW = {
    "GitHub", "GitLab", "JavaScript", "TypeScript", "PyPI", "LaTeX", "TeX",
    "BibTeX", "BibDesk", "macOS", "iOS", "iPadOS", "iPhone", "iPad", "YouTube",
    "PowerPoint", "OpenAI", "MathJax", "KaTeX", "PhD", "McDonald", "DevOps",
    "LuaLaTeX", "XeLaTeX", "pdfLaTeX", "WebKit", "NumPy", "SciPy",
}

CLOSING = re.compile(
    r"\b(close[sd]?|fix(e[sd])?|resolve[sd]?)\b:?\s+"
    r"([\w.-]+/[\w.-]+)?#\d+|"
    r"\b(close[sd]?|fix(e[sd])?|resolve[sd]?)\b:?\s+https://github\.com/\S+/(issues|pull)/\d+",
    re.IGNORECASE,
)
ISSUE_REF = re.compile(
    r"(?<![\w&/#])(?:[\w.-]+/[\w.-]+)?#\d+\b|https://github\.com/\S+/(?:issues|pull)/\d+|\bGH-\d+\b"
)
FIRST_PERSON = re.compile(
    r"\b(I(?![/-])|I'm|I've|I'd|I'll|[Mm]e|[Mm]y|[Mm]ine|[Ww]e|[Ww]e're|[Ww]e've|[Oo]ur|[Oo]urs|us)\b"
)
CAMEL = re.compile(r"(?<![\w`])([A-Z][a-z0-9]+(?:[A-Z][a-z0-9]*)+(?:\.jl)?|\w+\.jl)(?![\w`])")
SNAKE = re.compile(r"(?<![\w`])([A-Za-z]\w*_\w+[!?]?)(?![\w`])")
CALL = re.compile(r"(?<![\w`])([A-Za-z_][\w.]*!?\(\))")
URL = re.compile(r"https?://\S+")
LIST_ITEM = re.compile(r"^\s*([-*+]|\d+[.)])\s")
HEADING = re.compile(r"^\s{0,3}#{1,6}\s")
BOLD_LEADIN = re.compile(r"^\s*(?:(?:[-*+]|\d+[.)])\s+)?(\*\*|__)(?:(?!\1).)+\1")
TEST_COUNT = re.compile(
    r"\b(\d+|all|both|none)\b(\s+\S+){0,4}?\s+tests?\b.*\bfail(s|ed)?\s+(on|against|without|before)\b", re.I
)
# Conventional Commits prefix, e.g. "fix:" or "feat(parser)!:"
CC_PREFIX = r"(?:\w+(?:\([^)]*\))?!?:\s*)?"
NOT_IMPERATIVE = re.compile(
    CC_PREFIX + r"(Fixed|Added|Removed|Changed|Updated|Renamed|Moved|Improved|Implemented|Refactored|"
    r"Fixes|Adds|Removes|Changes|Updates|Renames|Moves|Improves|Implements|Refactors)\b",
    re.I,
)
# a commit whose purpose is the version itself (release, post-release bump)
RELEASE = re.compile(CC_PREFIX + r"(release|bump (the )?version|set (the )?version|version)\b", re.I)
VERSION_BUMP = re.compile(r"\b(bump(s|ed|ing)?|set(s|ting)?)\b.*\bversion\b|\bversion\b.*\bbump", re.I)
PLAN_REF = re.compile(
    r"\b(stage|step|phase|milestone|task|work ?package)\s+\d+[a-z]?\b|\bWP\d+\b"
    r"|\b(per|according to|following|as planned in) the (plan|brief)\b",
    re.I,
)
PLAN_FILE = re.compile(r"(?<![\w.-])(\w*[_-])?(brief|plan|progress|todo|tasks?)([_-][\w-]*)?\.md\b", re.I)
# merge summaries: this skill's form, GitHub's merge button, git's defaults
MERGE = re.compile(r"^Merge (#\d+ from |pull request #\d+ from |(remote-tracking )?branch(es)? |tag |commit )")
AUTO_MERGE = re.compile(r"^Merge (pull request #\d+ from |(remote-tracking )?branch(es)? |tag |commit )")
TRAILER = re.compile(r"^[A-Za-z]+(-[A-Za-z]+)+: \S")
TOKEN = re.compile(r"[^\s`]*(`+).+?\1\S*|\S+")


def strip_code(line):
    """Remove inline code spans from a line."""
    return re.sub(r"(`+)(.+?)\1", "", line)


def prose_lines(text):
    """Yield (lineno, line, in_fence) for each line."""
    in_fence = False
    for i, line in enumerate(text.splitlines(), start=1):
        if re.match(r"^\s*(```|~~~)", line):
            in_fence = not in_fence
            yield i, line, True
            continue
        yield i, line, in_fence


def overlong_ok(line):
    """Whether a line exceeds BODY_MAX only because of an unbreakable URL or code span.

    The token that crosses the limit must be the last one on the line, and
    must contain a URL, or be a code span that starts the line (after any
    indentation or list marker), as the skill asks for a span too long to fit.
    """
    tokens = list(TOKEN.finditer(line))
    crossing = next((i for i, m in enumerate(tokens) if m.end() > BODY_MAX), None)
    if crossing is None or crossing != len(tokens) - 1:
        return False
    word = tokens[crossing].group(0)
    if URL.search(word):
        return True
    first = 1 if tokens and LIST_ITEM.match(tokens[0].group(0) + " ") else 0
    return "`" in word and crossing == first


class Report:
    def __init__(self):
        self.errors = []
        self.warnings = []

    def error(self, lineno, msg):
        self.errors.append((lineno, msg))

    def warn(self, lineno, msg):
        self.warnings.append((lineno, msg))

    def print(self):
        for kind, items in (("ERROR", self.errors), ("warning", self.warnings)):
            for lineno, msg in sorted(items):
                loc = f"line {lineno}: " if lineno else ""
                print(f"{kind}: {loc}{msg}")
        if not self.errors and not self.warnings:
            print("OK")


def check_common(text, report, in_commit, skip=()):
    seen_code_hints = set()
    for lineno, line, in_fence in prose_lines(text):
        if in_fence or line.startswith("    ") or lineno in skip:
            continue
        prose = URL.sub("", strip_code(line))
        if FIRST_PERSON.search(prose) and not line.lstrip().startswith(">"):
            report.warn(lineno, "first person; write about the change, not the author")
        for regex in (CAMEL, SNAKE, CALL):
            for m in regex.finditer(prose):
                word = m.group(1)
                if word in CAMEL_ALLOW or word in seen_code_hints:
                    continue
                seen_code_hints.add(word)
                report.warn(lineno, f"`{word}` looks like code or a package name; put it in backticks")
        if not in_commit and TEST_COUNT.search(prose):
            report.warn(lineno, "do not report how many tests fail on master; say what they check")


def check_commit(text, report, parents=None):
    """Check a commit message; `parents` is the parent count of an existing commit."""
    lines = text.rstrip("\n").splitlines()
    # drop git's comment block from an editor template, if present
    if any(l.startswith("# Please enter the commit message") for l in lines):
        lines = [l for l in lines if not l.startswith("#")]
    while lines and not lines[0].strip():
        lines.pop(0)
    if not lines:
        report.error(0, "empty message")
        return
    subject = lines[0]
    n = len(subject)
    is_merge = bool(MERGE.match(subject)) or (parents or 0) > 1
    # the "(#N)" GitHub appends to a squash-merge title; only an existing
    # commit can be one, a draft is written by hand
    is_squash = parents is not None and bool(re.search(r"\s\(#\d+\)$", subject))
    if n > SUBJECT_MAX and not (is_merge or is_squash):
        report.error(1, f"summary line has {n} characters (max {SUBJECT_MAX})")
    elif n > SUBJECT_TARGET and not is_merge:
        report.warn(1, f"summary line has {n} characters (target {SUBJECT_TARGET}; acceptable only if code spans force it)")
    if subject.rstrip().endswith("."):
        report.warn(1, "summary line ends with a period")
    if NOT_IMPERATIVE.match(subject):
        report.warn(1, "summary line is not in the imperative (\"Fix\", not \"Fixed\"/\"Fixes\")")
    if len(lines) > 1 and lines[1].strip():
        report.error(2, "the summary line must be followed by a blank line")
    body = lines[2:] if len(lines) > 2 else []
    if not any(l.strip() for l in body) and not is_merge:
        report.warn(0, "no body; fine only if the summary describes the change completely")
    # trailers (Co-authored-by, ...) in the last paragraph are out of scope
    k = len(lines)
    while k > 2 and lines[k - 1].strip() and TRAILER.match(lines[k - 1]):
        k -= 1
    trailers = set(range(k + 1, len(lines) + 1)) if k >= 2 and not lines[k - 1].strip() else set()
    is_release = bool(RELEASE.match(subject))
    text = "\n".join(lines)
    for lineno, line, in_fence in prose_lines(text):
        if lineno > 1 and lineno not in trailers and not in_fence and len(line) > BODY_MAX and not overlong_ok(line):
            report.error(lineno, f"body line has {len(line)} characters (wrap at {BODY_MAX})")
        if in_fence:
            continue
        if HEADING.match(line):
            report.warn(lineno, "markdown heading; commit messages have none")
        prose = strip_code(line)
        if CLOSING.search(prose):
            report.error(lineno, "closing keyword in a commit message; `Closes #N` belongs at the end of the PR description")
        elif ISSUE_REF.search(prose) and not (lineno == 1 and (is_merge or is_squash)):
            report.error(lineno, "issue/PR reference in a commit message; references belong in the PR description")
        if lineno in trailers:
            continue
        if VERSION_BUMP.search(prose) and not is_merge and not is_release:
            report.warn(lineno, "mentions a version bump; leave incidental version bumps out of the message")
        if PLAN_REF.search(prose) or PLAN_FILE.search(line):
            report.warn(lineno, "seems to reference an internal plan (stage/step numbers, plan files); describe the change itself")
        # a code span split across lines
        if line.count("`") % 2 == 1 and "```" not in line:
            report.warn(lineno, "odd number of backticks; is a code span broken across lines?")
    skip = trailers | ({1} if AUTO_MERGE.match(subject) else set())
    check_common(text, report, in_commit=True, skip=skip)


def check_pr(text, report):
    lines = text.rstrip("\n").splitlines()
    while lines and not lines[-1].strip():
        lines.pop()
    if not any(l.strip() for l in lines):
        report.error(0, "empty PR description")
        return
    # trailing block of closing statements
    k = len(lines)
    while k > 0 and lines[k - 1].strip() and CLOSING.match(lines[k - 1].strip()):
        k -= 1
    closing_block = range(k + 1, len(lines) + 1)
    if k < len(lines) and k > 0 and lines[k - 1].strip():
        report.error(k + 1, "separate the closing statement(s) from the body with a blank line")
    if k < len(lines) and not any(l.strip() for l in lines[:k]):
        report.warn(1, "the description has only closing statements; explain what the PR does and why")
    for lineno in closing_block:
        if not CLOSING.fullmatch(lines[lineno - 1].strip().rstrip(".")):
            report.error(lineno, "one closing statement per line, nothing else (`Closes #12`, then `Closes #15` on the next line)")
    prev_prose = False
    wrapped = []
    headings = []
    for lineno, line, in_fence in prose_lines("\n".join(lines)):
        if in_fence:
            prev_prose = False
            continue
        prose = strip_code(line)
        if lineno not in closing_block and CLOSING.search(prose):
            report.error(lineno, "closing statement must be on its own line at the very end of the description")
        is_heading = bool(HEADING.match(line))
        if is_heading:
            headings.append(lineno)
        if BOLD_LEADIN.match(prose):
            report.error(lineno, "bold paragraph title or list-item lead-in; write it as plain prose")
        elif re.search(r"\*\*[^*]+\*\*|__[^_]+__", prose):
            report.warn(lineno, "bold text; avoid it")
        stripped = line.strip()
        is_block_start = (
            not stripped
            or LIST_ITEM.match(line)
            or stripped.startswith(("|", ">", "<", "#"))
        )
        if stripped and prev_prose and not is_block_start and lineno not in closing_block:
            wrapped.append(lineno)
        prev_prose = bool(stripped) and not is_heading and not stripped.startswith(("|", "<"))
    if headings:
        report.warn(headings[0], f"{len(headings)} heading(s); keep headings to a minimum (most PRs need none)")
    if wrapped:
        shown = ", ".join(map(str, wrapped[:8])) + (", ..." if len(wrapped) > 8 else "")
        report.warn(wrapped[0], f"looks hard-wrapped (continuation lines {shown}); keep each paragraph and list item on one line")
    check_common("\n".join(lines), report, in_commit=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("kind", choices=["commit", "pr"])
    parser.add_argument("file", nargs="?", help="message file, or - for stdin")
    parser.add_argument("--rev", help="check the message of this commit (commit mode only)")
    args = parser.parse_args()
    parents = None
    if args.rev:
        if args.kind != "commit":
            parser.error("--rev only works with 'commit'")
        out = subprocess.run(
            ["git", "log", "-1", "--format=%P%n%B", args.rev],
            check=True, capture_output=True, text=True, encoding="utf-8",
        ).stdout
        parent_line, _, text = out.partition("\n")
        parents = len(parent_line.split())
    elif args.file in (None, "-"):
        text = sys.stdin.buffer.read().decode("utf-8")
    else:
        with open(args.file, encoding="utf-8") as fh:
            text = fh.read()
    # count characters, not code points of a decomposed accent
    text = unicodedata.normalize("NFC", text)
    report = Report()
    if args.kind == "commit":
        check_commit(text, report, parents)
    else:
        check_pr(text, report)
    report.print()
    sys.exit(1 if report.errors else 0)


if __name__ == "__main__":
    main()
