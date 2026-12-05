---
name: commit-pr-messages
description: This skill should be used whenever writing, amending, or reviewing a git commit message or a pull request title or description, e.g. when the user asks to "commit this", "amend the commit", "open a PR", or "draft the PR description"
version: 0.1.0
---

# Commit and pull request messages

These rules apply to every commit message and every pull request (PR) title and description, in any repository. The path to the bundled checker (`scripts/check_message.py`) is relative to this skill's base directory, not to the working directory.

Agent attribution (`Co-authored-by:` trailers, "Generated with" lines, and similar) is out of scope. It is governed separately; neither add nor remove such lines on account of this skill.

## Project conventions take precedence

Only once per session, before writing the first message, look for project-specific conventions: `CONTRIBUTING.md` (also under `docs/` or `.github/`), a `commitlint` or `release-please` configuration, and the style of recent commits (`git log --format=%B -n 10`).

Honor every project convention that is compatible with this skill, such as Conventional Commits prefixes (``fix: handle empty input in `parse` ``), a different subject-line limit, or the sections of a PR template. When a clear project-specific instruction contradicts a rule here, follow the project's instruction and tell the user about the contradiction in one sentence, naming the file and the rule, so they can resolve it.

## GitHub-flavored markdown everywhere

Both commit messages and PR descriptions are GitHub-flavored markdown (GfM). The most important consequence is inline code: put everything that is code, or that a reader might type or search for, in backticks. Err on the side of marking something as code. This covers

- functions, macros, types, modules, variables, etc. (`load_config`, `@inbounds`, `ParserState`, `strict=true`),
- file and folder names (`pyproject.toml`, `tests/test_parser.py`, `docs/`),
- commands, flags, environment variables, and git refs (`make test`, `--force-with-lease`, `PYTHONPATH`, `master`),
- literal values and version strings (`nothing`, `0.10.0-dev`),
- CamelCase package names (`DataFrames`, `Documenter.jl`). A package with a version goes into one code span: `DataFrames v1.6`,
- inline math (`|ψ(t)⟩`, `x_max`).

Backticks belong in the commit summary line and the PR title too, not only in the body: "Skip `validate_schema` for empty input files".

Mind GitHub's autolinking. A `#` followed by a number always becomes a link to that issue or PR, so never use `#1`, `#2` to number items or steps. An `@name` notifies that GitHub user, so put it in backticks unless the notification is intended. In a PR description, link to a file in the repository with a full URL (`https://github.com/owner/repo/blob/<ref>/path`), because a relative link resolves against the PR's own URL and breaks.

Write in plain, impersonal prose about the change, never in the first person: "This does not use `regex` for the tokenizer", not "I did not use regex for the tokenizer".

## Commit messages

### Template

```
Summarize the change in 50 characters

Explain what changed and why, wrapped at 72 characters. The blank line
after the summary line is required.

- Bullet points are okay, with a hanging indent for continuation
  lines.
```

### Summary line

Write the summary in the imperative, so that it completes the sentence "If applied, this commit will <summary line>" ("Fix bug", not "Fixed bug" or "Fixes bug"), without a trailing period, and aim for 50 characters. Code spans count toward the limit, so a summary with inline code sometimes cannot meet it; an occasional longer summary is acceptable then. Keep it to at most 72 characters (GitHub truncates longer titles in its commit lists). Don't drop backticks or blur a precise identifier into vague words just to save characters.

### Body

Hard-wrap the body at 72 characters. Do not break a line inside a code span; if a span is too long to fit, start it on a new line. URLs and lines inside fenced code blocks may exceed the limit.

Write a body for every commit that is not completely described by its summary. The body says what changed and why, concretely. Be concise; a shorter message that says the same is better. Use paragraphs and, where it helps, a bullet list, but no markdown headings.

The message is self-contained and describes only the changes in this commit:

- No issue or PR references of any kind: no `#123`, no `(#123)` suffix, no `Owner/Repo#123`, no issue URL, no "see #123", and above all no closing keyword (`Closes`, `Fixes`, `Resolves`, and their variants). Merge commits are the exception (see below).
- No references to an internal plan the agent is following: no stage, step, phase, or work-package numbers ("Stage 3", "step 8c", "WP4"), no task IDs, and no plan or brief files ("per `BRIEF.md`", "as planned in `prompt_plan.md`"). Readers of the history don't have the plan, so describe the change itself.
- No mention of an incidental version bump (such as setting a `-dev` version in `Project.toml` alongside a feature). It rides along silently. A commit whose purpose is a release ("Release 1.4.0") describes the release, of course.

### Merge commits

A merge commit that merges a PR may reference it in its summary line, e.g.,

```
Merge #128 from branch `fix-config-reload`
```

or GitHub's own "Merge pull request #128 from owner/branch", or the `(#128)` that GitHub appends to squash-merge titles. A merge commit may have a body summarizing what the branch changes, and any small changes made in the merge itself (such as a version bump). Closing keywords stay out of merge commits as well. A merge summary generated by a tool (GitHub, `git merge-pr`, `git merge`) is exempt from the length limits.

## Pull request messages

### Title

Treat the PR title like a commit summary: imperative, backticks for code, no issue numbers. For a single-commit PR, it is usually the commit's summary line.

### Description

Never hard-wrap a PR description: every paragraph and every list item is one line. GitHub renders single newlines in PR descriptions as line breaks, so a hard-wrapped body shows ragged lines. This applies to a single-commit PR too, where GitHub fills in the description from the commit message: reflow that text into unwrapped paragraphs and add the context below.

A PR description is never blank. Where the commit messages say what changed, the PR description gives the broader context and tells the reviewer what the diff cannot:

- Start directly with what the PR does ("This fixes `load_config`, which ...", "This makes ..."). No preamble, no restated title.
- Explain the motivation and the problem concretely, independent of the commit messages, and the alternatives considered and rejected, if any.
- Relate the PR to the issues it addresses and to any related PRs, with references: `#125` in the same repository, `owner/repo#126` across repositories. For a PR that depends on or pairs with another, say which one and in what order they merge. Never invent or guess a number; reference only issues and PRs that have been looked up (`gh issue view <N>`, `gh pr view <N>`).
- Say what the tests check. Do not report how many of the new tests fail on `master`; describing what they check is enough.

Keep the description concise and its structure simple: plain paragraphs, with a bullet or numbered list where it helps. Keep headings to a minimum; most PRs need none, and a long one needs at most a few. Avoid bold text. Never use bold for paragraph titles or for the first sentence or fragment of a list item ("**Fix:** ..."); write the paragraph or item as plain prose instead. A project's PR template overrides this. Use backticks as described above, including for package names, versions, and inline math.

Keep the title and description current. When later commits change what the PR does, revise both to describe the PR as it now stands, without narrating how it got there.

### Closing issues

A closing statement (`Closes #N`) appears only in a PR description, never in a commit message. It goes at the very end of the description, on its own line, separated from the body by a blank line, never at the top. With several issues, give each its own line (`Closes #12` and `Closes #15`). An issue that the PR touches but does not resolve is referenced in the body ("Part of #12", "See #14") without a closing keyword.

## Mechanics and checking

Both commit messages and PR messages should be drafted in a local file. Write a commit message to a file and commit with `git commit -F <file>`, or use a heredoc with a quoted delimiter (`git commit -F - <<'EOF'`). Never pass a message with backticks through `git commit -m "..."`: the shell runs the backticked text as a command substitution.

Check a draft with `scripts/check_message.py`, which reports overlong lines, issue references, closing keywords, and references to internal plans in commits, misplaced `Closes` lines, apparent hard wraps, headings, and bold text in PR descriptions, first-person wording, and identifiers that look like code but lack backticks:

```
scripts/check_message.py commit <file>       # a draft commit message
scripts/check_message.py commit --rev HEAD   # an existing commit
scripts/check_message.py pr <file>           # a draft PR description
```

Before changing the description of an existing PR, fetch the live body (`gh pr view <N> --json body -q .body`), because the user often edits the text in the browser. Make targeted changes to that live version and keep the user's wording and style. Set the new body with `gh pr edit <N> --body-file <file>`, or, where `gh pr edit` fails, with `gh api -X PATCH repos/<owner>/<repo>/pulls/<N> -F body=@<file>` (`-F`, not `-f`: only `-F` reads the file). Afterwards, read the body back and check it before reporting success.

Merge commits may reference their PR in the summary line. Errors make it exit with status 1. Warnings are heuristics (a CamelCase word may be a product name rather than a package); judge each one.
