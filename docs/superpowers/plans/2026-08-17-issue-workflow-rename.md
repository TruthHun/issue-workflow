# Issue Workflow Skill Rename and README Bilingual Documentation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rename the Skill from its former assistant-suffixed identity to `issue-workflow`, migrate all internal references, and provide English-default and Chinese README documentation.

**Architecture:** Keep the existing Skill structure and runtime scripts unchanged. Rename only the Skill directory and user-facing identity/reference strings, while adding `README.md` as the default English entry point and `README.zh-CN.md` as the Chinese counterpart.

**Tech Stack:** Markdown Skill metadata, YAML agent metadata, Python unittest, shell-based repository scans.

## Global Constraints

- The canonical Skill identifier is `issue-workflow`.
- `README.md` is the default English documentation; `README.zh-CN.md` is the Chinese translation.
- Preserve the confirmation-first workflow, provider behavior, API commands, and test behavior.
- Do not commit, push, publish, or deploy.

---

### Task 1: Rename the Skill directory and update identity references

**Files:**
- Rename: the former assistant-suffixed Skill directory to `issue-workflow/`
- Modify: `issue-workflow/SKILL.md`, `issue-workflow/agents/openai.yaml`, `issue-workflow/references/reply-template.md`

**Interfaces:**
- Produces the canonical `$issue-workflow` Skill name and matching local paths for documentation and agent metadata.

- [x] **Step 1: Rename the directory**

Run the directory rename:

```bash
mv "$(find . -maxdepth 1 -type d -name 'issue-workflow*' ! -name issue-workflow -print -quit)" issue-workflow
```

Expected: all existing Skill files are under `issue-workflow/`.

- [x] **Step 2: Update identity and path references**

Change the Skill frontmatter `name`, heading, command paths, marker prefixes, Agent `default_prompt`, and any other former assistant-suffixed references to `issue-workflow`; leave legacy marker compatibility text unchanged where it refers to `issue-fix-automation`.

- [x] **Step 3: Scan for stale references**

Verify the canonical identity in the migrated runtime and documentation paths:

```bash
rg -n -F "issue-workflow" README.md README.zh-CN.md issue-workflow
```

Expected: all relevant runtime and documentation references use `issue-workflow`; a separate repository-wide scan confirms that the former identity is absent.

### Task 2: Add English-default and Chinese README files

**Files:**
- Modify: `README.md`
- Create: `README.zh-CN.md`

**Interfaces:**
- `README.md` documents installation/layout/usage in English and links to the Chinese README.
- `README.zh-CN.md` documents the same workflow in Chinese and links back to the English default.

- [x] **Step 1: Write the English README**

Include the Skill purpose, confirmation gates, supported providers, repository-selection requirement, installation layout, invocation as `$issue-workflow`, read/write command distinction, token environment variables without exposing secrets, local test command, and a link to `README.zh-CN.md`.

- [x] **Step 2: Write the Chinese README**

Translate the same sections and operational boundaries, retain exact command names and paths, and link back to `README.md`.

- [x] **Step 3: Check documentation consistency**

Compare both README files for matching invocation, command, path, provider, confirmation, and test instructions.

### Task 3: Validate the rename and documentation migration

**Files:**
- Test: `issue-workflow/scripts/test_issue_api.py`

- [x] **Step 1: Run the offline tests**

Run:

```bash
python3 -m unittest discover -s issue-workflow/scripts -p 'test_*.py'
```

Expected: all tests pass.

- [x] **Step 2: Verify stale-name and private-repository scans**

Search the repository for the sanitized repository identifier and inspect the final diff for any private identifier:

```bash
rg -n -F "truthhun/example" .
```

Expected: no stale production/documentation references and no private repository string.

- [x] **Step 3: Review final worktree diff**

Run:

```bash
git status --short
git diff -- README.md README.zh-CN.md issue-workflow
```

Expected: only the requested rename, reference migration, and bilingual README changes are present; no commit is created.
