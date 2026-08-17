#!/usr/bin/env python3
import importlib.util
import sys
import unittest
from pathlib import Path


SCRIPT = Path(__file__).with_name("issue_api.py")
SPEC = importlib.util.spec_from_file_location("issue_api_test_module", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


class IssueApiTests(unittest.TestCase):
    def test_parse_repo_accepts_https_and_git_urls(self):
        self.assertEqual(
            MODULE.parse_repo("gitee", "https://gitee.com/truthhun/example.git"),
            MODULE.Repo("gitee", "truthhun", "example"),
        )
        self.assertEqual(
            MODULE.parse_repo("github", "git@github.com:octo/demo.git"),
            MODULE.Repo("github", "octo", "demo"),
        )

    def test_query_contains_provider_neutral_filters(self):
        args = type(
            "Args",
            (),
            {
                "state": "all",
                "sort": "updated",
                "direction": "desc",
                "assignee": "alice",
                "labels": "bug,ui",
                "milestone": "2",
            },
        )()
        self.assertEqual(
            MODULE.query_for_list(args),
            {
                "state": "all",
                "sort": "updated",
                "direction": "desc",
                "per_page": "100",
                "assignee": "alice",
                "labels": "bug,ui",
                "milestone": "2",
            },
        )

    def test_normalize_issue_preserves_string_number_and_branch(self):
        result = MODULE.normalize_issue(
            "gitee",
            {
                "number": "IABC",
                "title": "Fix",
                "branch": "feat/legal",
                "assignee": {"username": "alice"},
                "labels": [{"name": "bug"}],
                "milestone": {"name": "M1"},
            },
        )
        self.assertEqual(result["number"], "IABC")
        self.assertEqual(result["assignees"], ["alice"])
        self.assertEqual(result["labels"], ["bug"])
        self.assertEqual(result["milestone"], "M1")
        self.assertTrue(MODULE.branch_matches(result, "feat/legal"))
        self.assertFalse(MODULE.branch_matches(result, "main"))

    def test_github_pull_request_detection(self):
        result = MODULE.normalize_issue("github", {"number": 1, "pull_request": {"url": "x"}})
        self.assertTrue(result["is_pull_request"])

    def test_gitee_update_fields_use_native_progressing_and_csv_labels(self):
        args = type(
            "Args",
            (),
            {
                "state": "progressing",
                "assignee": "alice",
                "labels": "enhancement,legal",
                "milestone": "12",
            },
        )()
        self.assertEqual(
            MODULE.build_update_fields("gitee", args),
            {
                "state": "progressing",
                "assignee": "alice",
                "labels": "enhancement,legal",
                "milestone": 12,
            },
        )

    def test_update_can_explicitly_clear_metadata(self):
        args = type(
            "Args",
            (),
            {"state": None, "assignee": "none", "labels": "none", "milestone": "none"},
        )()
        self.assertEqual(
            MODULE.build_update_fields("gitee", args),
            {"assignee": None, "labels": "", "milestone": None},
        )

    def test_github_create_fields_use_assignees_array_and_label_array(self):
        args = type(
            "Args",
            (),
            {
                "title": "New request",
                "body": "Details",
                "body_file": None,
                "assignee": "alice",
                "labels": "enhancement,ui",
                "milestone": "3",
            },
        )()
        self.assertEqual(
            MODULE.build_create_fields("github", args),
            {
                "title": "New request",
                "body": "Details",
                "assignees": ["alice"],
                "labels": ["enhancement", "ui"],
                "milestone": 3,
            },
        )

    def test_provider_specific_issue_endpoints(self):
        gitee = MODULE.issue_update_endpoint(MODULE.Repo("gitee", "owner", "repo"), "IK1")
        github = MODULE.issue_update_endpoint(MODULE.Repo("github", "owner", "repo"), "12")
        self.assertIn("/repos/owner/issues/IK1?repo=repo", gitee)
        self.assertTrue(github.endswith("/repos/owner/repo/issues/12"))


if __name__ == "__main__":
    unittest.main()
