# Commit and pull request messages

Guidelines for writing git commit messages and GitHub pull request (PR) descriptions, packaged as an [agent skill](https://agentskills.io) in [`SKILL.md`](SKILL.md). The rules apply equally to human contributors and to coding agents. Projects can link to this repository from their `CONTRIBUTING.md` instead of repeating the rules.

## The rules in short

Commit messages and PR descriptions are both [GitHub-flavored markdown](https://github.github.com/gfm/). Put everything that is code, or that a reader might type or search for, in backticks: functions, types, file names, commands, flags, versions, and CamelCase package names like `DataFrames`. This includes the commit summary line and the PR title. When in doubt, mark it as code.

A commit message looks like this:

```
Summarize the change in about 50 characters

The summary line completes the sentence "If applied, this commit will
…": "Fix bug", not "Fixed bug" or "Fixes bug". It has no trailing
period and at most 72 characters. A blank line separates it from the
body.

The body says concisely what changed and why. It is hard-wrapped at 72
characters, without breaking a code span like `load_config` across two
lines.

- Bullet lists are fine, with a hanging indent for continuation
  lines.
- Markdown headings are not.

The message describes only this commit. It does not reference issues
or pull requests and never contains a closing keyword like
`Closes #12`. Nor does it mention internal plans ("step 3") or an
incidental version bump.
```

Merge commits are the exception: they reference the merged PR in their summary line, like ``Merge #128 from branch `fix-config-reload` ``.

A PR description is never hard-wrapped, because GitHub shows every newline in it as a line break. It starts with what the PR does and gives the reviewer what the diff cannot: the motivation, the alternatives considered, the related issues and pull requests, and what the tests check. It is concise, uses few or no headings, and no bold text. References to issues and other PRs belong here, and only to ones that actually exist. A closing statement like `Closes #12` goes on its own line at the very end, after a blank line. When later commits change what the PR does, update the title and description to match.

Conventions of a particular project, like [Conventional Commits](https://www.conventionalcommits.org) prefixes or a PR template, take precedence where they differ. [`SKILL.md`](SKILL.md) has the full rules.

## Checking a message

[`scripts/check_message.py`](scripts/check_message.py) checks a draft against these rules. It needs only Python 3.10 or newer:

```
python3 scripts/check_message.py commit message.txt    # a draft commit message
python3 scripts/check_message.py commit --rev HEAD     # an existing commit
python3 scripts/check_message.py pr pr_message.md      # a draft PR description
```

Errors (such as an overlong line or `Closes #12` in a commit) make it exit with status 1. Warnings (such as an identifier that might need backticks) are heuristics.

## Using the skill with a coding agent

For [Claude Code](https://code.claude.com/docs/en/skills), clone this repository into your personal skills folder:

```
git clone https://github.com/goerz/commit-pr-messages.git ~/.claude/skills/commit-pr-messages
```

To make the skill available to everyone working on a project, copy `SKILL.md` and `scripts/` into the project's `.claude/skills/commit-pr-messages/` folder. Other agents that read `SKILL.md` files can use it the same way.

## Referencing these guidelines in a project

Add a paragraph like the following to the project's `CONTRIBUTING.md`:

```
Commit messages and pull request descriptions follow the guidelines at https://github.com/goerz/commit-pr-messages.
```

## License

This work is dedicated to the public domain under [CC0 1.0](LICENSE). Copy, adapt, and include it in any project without attribution.
