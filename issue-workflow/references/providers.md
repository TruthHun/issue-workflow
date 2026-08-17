# Provider reference

## Authentication

Never save tokens in this skill, the repository, command history, or output. Read them from environment variables only.

| Provider | Default variable | API base | Auth header |
|---|---|---|---|
| GitHub | `GITHUB_TOKEN` | `https://api.github.com` | `Authorization: Bearer <token>` |
| Gitee | `GITEE_TOKEN` | `https://gitee.com/api/v5` | `Authorization: token <token>` |

Use the smallest permissions that support the requested operation. Reading Issues needs read access. Publishing a comment needs Issue/comment write access. Reading or pushing repository code is a separate Git permission and is not granted by the Issue API token automatically.

For the full workflow, the token must have read/write access to Issues and Issue comments. For Gitee personal access tokens, enable both `issues` and `notes` with read/write permissions: `issues` is used for Issues and `notes` is used for Issue comments and discussion notes. For GitHub, grant Issues read/write permission; Issue comments use the same Issues permission. A read-only token can only support the read commands.

## Endpoint mapping

| Operation | GitHub | Gitee |
|---|---|---|
| List Issues | `GET /repos/{owner}/{repo}/issues` | `GET /repos/{owner}/{repo}/issues` |
| Get Issue | `GET /repos/{owner}/{repo}/issues/{number}` | `GET /repos/{owner}/{repo}/issues/{number}` |
| List comments | `GET /repos/{owner}/{repo}/issues/{number}/comments` | `GET /repos/{owner}/{repo}/issues/{number}/comments` |
| Update Issue metadata | `PATCH /repos/{owner}/{repo}/issues/{number}` with JSON | `PATCH /repos/{owner}/issues/{number}?repo={repo}` with form fields |
| Create Issue | `POST /repos/{owner}/{repo}/issues` with JSON | `POST /repos/{owner}/issues?repo={repo}` with JSON |
| Create comment | `POST /repos/{owner}/{repo}/issues/{number}/comments` | `POST /repos/{owner}/{repo}/issues/{number}/comments` |

The script uses JSON request/response bodies and follows pagination without exposing authorization headers.

## Field differences

- GitHub Issue numbers are integers. GitHub Issue endpoints can include Pull Requests; identify them by `pull_request` and exclude them unless explicitly requested.
- Gitee Issue numbers can be strings such as `I123ABC`; preserve the exact value in URLs and output.
- Both providers expose labels, assignee data, milestone data, state, timestamps, body, and HTML URL, but nested field names can vary. Use the normalized output from the script instead of assuming one provider's raw schema.
- GitHub Issue state is only `open` or `closed`. Treat “in progress” as an agreed progress label while keeping the Issue open; never send Gitee's `progressing` to GitHub.
- Gitee supports `open`, `progressing`, `closed`, and `rejected`; its `progressing` state is the native “in progress” state.
- Update labels as a complete set: read existing labels first, merge the user-confirmed additions, and send the complete result so existing labels are not accidentally removed.
- Gitee update/create metadata uses provider-specific field encoding and may require Issue write permission. Confirm the exact payload before sending it.
- Gitee responses may expose `branch`. Treat it as an Issue association and post-filter when necessary.
- GitHub has no general Issue branch field. A GitHub branch filter requires explicit evidence from a linked Pull Request, an Issue reference, or user-provided metadata; otherwise report it as unsupported.

## Pagination and rate limits

Use `per_page=100` where supported and stop at `--max-pages` or `--max-issues`. Keep list reads bounded. Do not automatically retry a write. A read may be retried only for transient `429` or `5xx` responses, with a small bounded retry count and no token in logs.
