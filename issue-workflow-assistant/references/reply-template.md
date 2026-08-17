# Issue Reply Templates

These templates are structural drafts. Replace every placeholder, translate the headings and content into `issue_language`, show the complete draft to the user, and obtain explicit confirmation before publishing. Use a separate idempotency marker for each comment type.

## Defect analysis

```markdown
<!-- issue-workflow-assistant: analysis:PROVIDER/OWNER/REPO#NUMBER -->

## Defect Analysis

### Observed behavior
- OBSERVED_BEHAVIOR

### Reproduction conditions
- REPRODUCTION_CONDITIONS

### Root-cause evidence
- `path/to/file:line`: EVIDENCE

### Impact and severity
- SEVERITY_AND_IMPACT

### Unverified boundaries
- LIMITATION_OR_NONE
```

## Repair plan

```markdown
<!-- issue-workflow-assistant: plan:PROVIDER/OWNER/REPO#NUMBER -->

## Repair Plan

### Goal
- ACCEPTANCE_CRITERIA

### Planned changes
1. FILE_OR_COMPONENT: CHANGE
2. FILE_OR_COMPONENT: CHANGE

### Validation plan
- COMMAND_OR_MANUAL_CASE

### Risks and boundaries
- RISK_OR_LIMITATION
```

## Repair result

```markdown
<!-- issue-workflow-assistant: result:PROVIDER/OWNER/REPO#NUMBER -->

## Repair Result: STATUS

### Summary
- SUMMARY

### Changes
- `path/to/file`: CHANGE

### Validation results
- `COMMAND`: PASS/FAIL/BLOCKED/NOT RUN

### Unverified boundaries
- LIMITATION_OR_NONE

### Related information
- Branch: BRANCH_OR_NONE
- Commit/Pull Request: LINK_OR_NOT_CREATED
```

## Status rules

- `FIXED`: the requested behavior is implemented and relevant validation passed.
- `PARTIAL`: some requested behavior is implemented, but explicit work remains.
- `BLOCKED`: an external dependency, permission, environment, or user decision prevents progress.
- `NOT RUN`: no meaningful validation was executed.
- Never claim deployment, production acceptance, database verification, browser/device acceptance, or passing tests without direct evidence.
