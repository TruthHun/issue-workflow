#!/usr/bin/env python3
"""Dependency-free GitHub/Gitee Issue reader, writer, and comment client.

The skill controls when this script is allowed to perform a write. The script
itself does not commit, push, create PRs, or make decisions about confirmation.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlparse
from urllib.request import Request, urlopen


DEFAULT_API_BASE = {
    "github": "https://api.github.com",
    "gitee": "https://gitee.com/api/v5",
}


class IssueAPIError(RuntimeError):
    """A safe-to-display API error with credentials removed."""


@dataclass(frozen=True)
class Repo:
    provider: str
    owner: str
    name: str


def parse_repo(provider: str, value: str) -> Repo:
    provider = provider.lower().strip()
    if provider not in DEFAULT_API_BASE:
        raise ValueError("provider must be github or gitee")

    raw = value.strip().rstrip("/")
    if raw.endswith(".git"):
        raw = raw[:-4]

    if "://" in raw:
        parts = [part for part in urlparse(raw).path.split("/") if part]
    elif raw.startswith("git@") and ":" in raw:
        parts = [part for part in raw.split(":", 1)[1].split("/") if part]
    else:
        parts = [part for part in raw.split("/") if part]

    if len(parts) < 2:
        raise ValueError("repo must be owner/name or a repository URL")
    return Repo(provider, parts[-2], parts[-1])


def api_base(provider: str) -> str:
    return os.environ.get(f"{provider.upper()}_API_BASE", DEFAULT_API_BASE[provider]).rstrip("/")


def token_from_env(provider: str, token_env: str | None) -> str:
    env_name = token_env or f"{provider.upper()}_TOKEN"
    token = os.environ.get(env_name, "").strip()
    if not token:
        raise IssueAPIError(f"missing token environment variable: {env_name}")
    return token


def auth_headers(provider: str, token: str) -> dict[str, str]:
    result = {
        "Accept": "application/vnd.github+json" if provider == "github" else "application/json",
        "User-Agent": "issue-workflow-assistant/1.0",
    }
    if provider == "github":
        result["Authorization"] = f"Bearer {token}"
        result["X-GitHub-Api-Version"] = os.environ.get("GITHUB_API_VERSION", "2022-11-28")
    else:
        result["Authorization"] = f"token {token}"
    return result


def endpoint(repo: Repo, suffix: str) -> str:
    owner = quote(repo.owner, safe="")
    name = quote(repo.name, safe="")
    return f"{api_base(repo.provider)}/repos/{owner}/{name}/{suffix.lstrip('/')}"


def request_json(
    method: str,
    url: str,
    provider: str,
    token: str,
    payload: dict[str, Any] | None = None,
    *,
    form: bool = False,
) -> Any:
    if payload is None:
        body = None
    elif form:
        body = urlencode(payload).encode("utf-8")
    else:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = Request(url, data=body, headers=auth_headers(provider, token), method=method)
    if body is not None:
        request.add_header(
            "Content-Type",
            "application/x-www-form-urlencoded" if form else "application/json",
        )

    try:
        with urlopen(request, timeout=30) as response:
            raw = response.read()
    except HTTPError as exc:
        detail = ""
        try:
            detail = exc.read().decode("utf-8", errors="replace")[:500]
        except Exception:
            pass
        raise IssueAPIError(f"HTTP {exc.code} from {provider} API: {detail}") from None
    except URLError as exc:
        raise IssueAPIError(f"network error calling {provider} API: {exc.reason}") from None

    if not raw:
        return None
    try:
        return json.loads(raw.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise IssueAPIError(f"invalid JSON response from {provider} API: {exc}") from None


def query_for_list(args: argparse.Namespace) -> dict[str, str]:
    query: dict[str, str] = {
        "state": args.state,
        "sort": args.sort,
        "direction": args.direction,
        "per_page": "100",
    }
    for name in ("assignee", "labels", "milestone"):
        value = getattr(args, name)
        if value:
            query[name] = value
    return query


def normalize_issue(provider: str, raw: dict[str, Any], include_body: bool = False) -> dict[str, Any]:
    assignees = raw.get("assignees") or []
    if not assignees and raw.get("assignee"):
        assignees = [raw["assignee"]]
    labels = raw.get("labels") or []
    milestone = raw.get("milestone")
    result: dict[str, Any] = {
        "id": raw.get("id"),
        "number": raw.get("number"),
        "title": raw.get("title", ""),
        "state": raw.get("state"),
        "html_url": raw.get("html_url"),
        "updated_at": raw.get("updated_at"),
        "created_at": raw.get("created_at"),
        "assignees": [
            item.get("login") or item.get("username")
            for item in assignees
            if isinstance(item, dict)
        ],
        "labels": [item.get("name", item) if isinstance(item, dict) else item for item in labels],
        "milestone": (
            milestone.get("title") or milestone.get("name") or milestone.get("number")
            if isinstance(milestone, dict)
            else milestone
        ),
        "branch": raw.get("branch") or raw.get("source_branch"),
        "is_pull_request": bool(raw.get("pull_request")),
        "provider": provider,
    }
    if include_body:
        result["body"] = raw.get("body")
    return result


def branch_matches(issue: dict[str, Any], branch: str | None) -> bool:
    return not branch or issue.get("branch") == branch


def list_issues(args: argparse.Namespace) -> dict[str, Any]:
    repo = parse_repo(args.provider, args.repo)
    token = token_from_env(repo.provider, args.token_env)
    query = query_for_list(args)
    collected: list[dict[str, Any]] = []
    pages_read = 0
    warnings: list[str] = []

    for page in range(1, args.max_pages + 1):
        pages_read = page
        query["page"] = str(page)
        data = request_json(
            "GET",
            f"{endpoint(repo, 'issues')}?{urlencode(query)}",
            repo.provider,
            token,
        )
        if not isinstance(data, list):
            raise IssueAPIError("Issue list response is not an array")
        for raw in data:
            issue = normalize_issue(repo.provider, raw)
            if issue["is_pull_request"] and not args.include_pulls:
                continue
            if not branch_matches(issue, args.issue_branch):
                continue
            collected.append(issue)
            if len(collected) >= args.max_issues:
                break
        if len(collected) >= args.max_issues or len(data) < 100:
            break

    if args.issue_branch and repo.provider == "github":
        warnings.append("GitHub has no standard Issue branch field; branch filtering only matches explicit response metadata.")
    if args.issue_branch and repo.provider == "gitee":
        warnings.append("Gitee branch filtering was applied client-side against the returned branch field.")

    return {
        "provider": repo.provider,
        "repository": f"{repo.owner}/{repo.name}",
        "filters": {
            "assignee": args.assignee,
            "labels": args.labels,
            "milestone": args.milestone,
            "state": args.state,
            "issue_branch": args.issue_branch,
        },
        "pages_read": pages_read,
        "client_filtered": bool(args.issue_branch),
        "warnings": warnings,
        "issues": collected,
    }


def get_issue(args: argparse.Namespace) -> dict[str, Any]:
    repo = parse_repo(args.provider, args.repo)
    token = token_from_env(repo.provider, args.token_env)
    raw = request_json("GET", endpoint(repo, f"issues/{quote(args.issue, safe='')}"), repo.provider, token)
    if not isinstance(raw, dict):
        raise IssueAPIError("Issue response is not an object")
    return normalize_issue(repo.provider, raw, include_body=True)


def list_comments(args: argparse.Namespace) -> Any:
    repo = parse_repo(args.provider, args.repo)
    token = token_from_env(repo.provider, args.token_env)
    issue_path = f"issues/{quote(args.issue, safe='')}/comments"
    comments: list[Any] = []
    for page in range(1, args.max_pages + 1):
        query = urlencode({"per_page": "100", "page": str(page)})
        data = request_json("GET", f"{endpoint(repo, issue_path)}?{query}", repo.provider, token)
        if not isinstance(data, list):
            raise IssueAPIError("Issue comments response is not an array")
        comments.extend(data)
        if len(data) < 100:
            break
    return comments


_UNSET = object()


def optional_scalar(value: str | None) -> str | None | object:
    """Return a trimmed value, None for an explicit clear, or _UNSET if omitted."""
    if value is None:
        return _UNSET
    normalized = value.strip()
    if normalized.lower() in {"none", "null", "-"}:
        return None
    if not normalized:
        raise IssueAPIError("metadata values must not be blank; use none to clear")
    return normalized


def csv_values(value: str | None) -> list[str] | None:
    if value is None:
        return None
    normalized = value.strip()
    if normalized.lower() in {"none", "null", "-"}:
        return []
    values = [item.strip() for item in normalized.split(",") if item.strip()]
    if not values:
        raise IssueAPIError("labels must not be blank; use none to clear")
    return values


def parse_milestone(value: str | None) -> int | None | object:
    parsed = optional_scalar(value)
    if parsed is _UNSET or parsed is None:
        return parsed
    try:
        return int(parsed)
    except ValueError:
        raise IssueAPIError("milestone must be a numeric platform ID/number, or none") from None


def validate_state(provider: str, state: str) -> str:
    allowed = {
        "github": {"open", "closed"},
        "gitee": {"open", "progressing", "closed", "rejected"},
    }[provider]
    normalized = state.strip().lower()
    if normalized not in allowed:
        options = ", ".join(sorted(allowed))
        raise IssueAPIError(f"{provider} state must be one of: {options}")
    return normalized


def issue_update_endpoint(repo: Repo, issue: str) -> str:
    if repo.provider == "gitee":
        return (
            f"{api_base(repo.provider)}/repos/{quote(repo.owner, safe='')}"
            f"/issues/{quote(issue, safe='')}?{urlencode({'repo': repo.name})}"
        )
    return endpoint(repo, f"issues/{quote(issue, safe='')}")


def issue_create_endpoint(repo: Repo) -> str:
    if repo.provider == "gitee":
        return (
            f"{api_base(repo.provider)}/repos/{quote(repo.owner, safe='')}"
            f"/issues?{urlencode({'repo': repo.name})}"
        )
    return endpoint(repo, "issues")


def build_update_fields(provider: str, args: argparse.Namespace) -> dict[str, Any]:
    fields: dict[str, Any] = {}
    if args.state is not None:
        fields["state"] = validate_state(provider, args.state)

    assignee = optional_scalar(args.assignee)
    if assignee is not _UNSET:
        fields["assignee"] = assignee

    labels = csv_values(args.labels)
    if labels is not None:
        fields["labels"] = ",".join(labels) if provider == "gitee" else labels

    milestone = parse_milestone(args.milestone)
    if milestone is not _UNSET:
        fields["milestone"] = milestone

    if not fields:
        raise IssueAPIError("update requires at least one of state, assignee, labels, milestone")
    return fields


def build_create_fields(provider: str, args: argparse.Namespace) -> dict[str, Any]:
    body = Path(args.body_file).read_text(encoding="utf-8") if args.body_file else args.body
    fields: dict[str, Any] = {"title": args.title}
    if body is not None:
        fields["body"] = body

    assignee = optional_scalar(args.assignee)
    if assignee is not _UNSET and assignee is not None:
        fields["assignee" if provider == "gitee" else "assignees"] = (
            assignee if provider == "gitee" else [assignee]
        )

    labels = csv_values(args.labels)
    if labels is not None:
        fields["labels"] = ",".join(labels) if provider == "gitee" else labels

    milestone = parse_milestone(args.milestone)
    if milestone is not _UNSET and milestone is not None:
        fields["milestone"] = milestone
    return fields


def update_issue(args: argparse.Namespace) -> dict[str, Any]:
    repo = parse_repo(args.provider, args.repo)
    token = token_from_env(repo.provider, args.token_env)
    fields = build_update_fields(repo.provider, args)
    request_fields = {
        key: ("" if value is None else value)
        for key, value in fields.items()
    }
    result = request_json(
        "PATCH",
        issue_update_endpoint(repo, args.issue),
        repo.provider,
        token,
        request_fields,
        form=repo.provider == "gitee",
    )
    if not isinstance(result, dict):
        raise IssueAPIError("Issue update response is not an object")
    return normalize_issue(repo.provider, result)


def create_issue(args: argparse.Namespace) -> dict[str, Any]:
    repo = parse_repo(args.provider, args.repo)
    token = token_from_env(repo.provider, args.token_env)
    fields = build_create_fields(repo.provider, args)
    result = request_json(
        "POST",
        issue_create_endpoint(repo),
        repo.provider,
        token,
        fields,
    )
    if not isinstance(result, dict):
        raise IssueAPIError("Issue creation response is not an object")
    return normalize_issue(repo.provider, result)


def create_comment(args: argparse.Namespace) -> Any:
    repo = parse_repo(args.provider, args.repo)
    token = token_from_env(repo.provider, args.token_env)
    body = Path(args.body_file).read_text(encoding="utf-8") if args.body_file else args.body
    if not body or not body.strip():
        raise IssueAPIError("comment body must not be empty")
    issue_path = f"issues/{quote(args.issue, safe='')}/comments"
    return request_json("POST", endpoint(repo, issue_path), repo.provider, token, {"body": body})


def add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--provider", required=True, choices=("github", "gitee"))
    parser.add_argument("--repo", required=True, help="owner/name or repository URL")
    parser.add_argument("--token-env", help="override the provider token environment variable")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    listing = sub.add_parser("list", help="list and normalize repository Issues")
    add_common(listing)
    listing.add_argument("--assignee")
    listing.add_argument("--labels")
    listing.add_argument("--milestone")
    listing.add_argument("--state", default="open")
    listing.add_argument("--sort", default="updated")
    listing.add_argument("--direction", default="desc", choices=("asc", "desc"))
    listing.add_argument("--issue-branch")
    listing.add_argument("--max-issues", type=int, default=20)
    listing.add_argument("--max-pages", type=int, default=10)
    listing.add_argument("--include-pulls", action="store_true")

    detail = sub.add_parser("get", help="get one normalized Issue")
    add_common(detail)
    detail.add_argument("--issue", required=True)

    comments = sub.add_parser("comments", help="read comments for one Issue")
    add_common(comments)
    comments.add_argument("--issue", required=True)
    comments.add_argument("--max-pages", type=int, default=10)

    update = sub.add_parser("update", help="update Issue metadata after user confirmation")
    add_common(update)
    update.add_argument("--issue", required=True)
    update.add_argument("--state", help="provider-native state; use progressing for Gitee")
    update.add_argument("--assignee", help="username, or none to clear")
    update.add_argument("--labels", help="comma-separated labels, or none to clear")
    update.add_argument("--milestone", help="numeric ID/number, or none to clear")

    create = sub.add_parser("create", help="create an Issue after user confirmation")
    add_common(create)
    create.add_argument("--title", required=True)
    body_group = create.add_mutually_exclusive_group()
    body_group.add_argument("--body")
    body_group.add_argument("--body-file")
    create.add_argument("--assignee", help="username; none leaves it unassigned")
    create.add_argument("--labels", help="comma-separated labels")
    create.add_argument("--milestone", help="numeric ID/number")

    comment = sub.add_parser("comment", help="create one Issue comment after user confirmation")
    add_common(comment)
    comment.add_argument("--issue", required=True)
    body_group = comment.add_mutually_exclusive_group(required=True)
    body_group.add_argument("--body")
    body_group.add_argument("--body-file")
    return parser


def main(argv: Iterable[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "list":
            result = list_issues(args)
        elif args.command == "get":
            result = get_issue(args)
        elif args.command == "comments":
            result = list_comments(args)
        elif args.command == "comment":
            result = create_comment(args)
        elif args.command == "update":
            result = update_issue(args)
        else:
            result = create_issue(args)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (IssueAPIError, ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
