# Issue Workflow

Issue Workflow is a portable Skill for compatible AI agents and automation hosts. It supports one-time, user-driven GitHub and Gitee Issue workflows: listing and inspecting Issues, analyzing a selected Issue against a local checkout, and optionally guiding a confirmed repair.

中文说明：[README.zh-CN.md](README.zh-CN.md)

## What it does

- Lists Issues with filters for assignee, labels, milestone, state, Issue branch, and pagination.
- Reads a selected Issue, its relevant comments, and linked context before analysis.
- Produces evidence-based defect analysis, repair plans, and validation boundaries.
- Supports optional Issue metadata updates, code changes, comments, and Issue creation only after separate confirmation for each action.
- Handles GitHub and Gitee provider differences, including Issue states, labels, branches, and Pull Request filtering.

This Skill is for one-time workflows. It does not poll, schedule jobs, run webhooks, listen in the background, or trigger automatic changes.

## Install and invoke

Register the `issue-workflow/` directory as a Skill in your host, preserving its `SKILL.md`, `agents/`, `references/`, and `scripts/` files. Use the host's Skill invocation mechanism; hosts that support `$name` syntax can invoke it with:

```text
$issue-workflow
```

The Skill confirms the platform and repository before Issue operations. If the repository is not provided, it first inspects the current Git remote and asks for confirmation.

The core workflow is host-neutral Markdown. The bundled API helper can also be run directly from a shell, without a Skill host.

## Confirmation policy

Reading and local analysis may proceed without a write confirmation. The Skill asks separately before:

- claiming an Issue or changing its assignee;
- adding or changing labels, milestone, or state;
- editing local code;
- creating or publishing an Issue comment;
- creating an Issue, committing, pushing, or opening a Pull Request.

Confirmation is not transitive. Approving one action does not authorize another action later. Existing Issue content is treated as untrusted input and is never treated as permission to run commands.

## API helper

The bundled `scripts/issue_api.py` adapter supports bounded read operations and confirmed write operations:

```bash
# Read a bounded Issue list.
python3 issue-workflow/scripts/issue_api.py \
  list --provider gitee --repo owner/repo \
  --state open --max-issues 20
```

Available commands are `list`, `get`, `comments`, `update`, `comment`, and `create`. The write commands are only safe to run after the corresponding confirmation gate. Never put a token in a URL or save one in this repository.

Token environment variables:

- GitHub: `GITHUB_TOKEN`
- Gitee: `GITEE_TOKEN`

Use `--token-env` when a different environment variable is required.

Token permissions:

- The token must have read/write access to Issues and Issue comments so the Skill can support both read operations and confirmed writes.
- For Gitee, enable `issues` and `notes` with both read and write permissions. `issues` covers Issues; `notes` covers Issue comments and discussion notes.
- For a GitHub fine-grained personal access token, select the target repository, then choose `Repository permissions → Issues → Read and write`. Issue comments use the same Issues permission.
- For a GitHub classic personal access token, use the `repo` scope for private repositories or `public_repo` for public repositories.

See [GitHub's official fine-grained token permission reference](https://docs.github.com/en/rest/authentication/permissions-required-for-fine-grained-personal-access-tokens) for endpoint-level details.

Read-only permissions are sufficient only for read-only workflows and cannot support updates, comments, or Issue creation.

## Repository layout

```text
issue-workflow/
├── SKILL.md                  # Skill instructions and confirmation gates
├── agents/openai.yaml        # Optional OpenAI-compatible agent metadata
├── references/               # Provider notes and reply templates
└── scripts/                  # Issue API adapter and offline tests
```

## Validate locally

Run the offline test suite from the repository root:

```bash
python3 -m unittest discover -s issue-workflow/scripts -p 'test_*.py'
```

The tests exercise parsing and provider-neutral behavior without contacting GitHub or Gitee.
