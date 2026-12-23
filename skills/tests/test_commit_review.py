"""Offline tests of the Git Skill's read-only review functions."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


GUARDS = (
    Path(__file__).resolve().parents[1]
    / "git-repository-workflows/scripts/commit-review.sh"
)
PRELUDE = """
# 仅加载只读审阅函数，合成回执不调用真实 Git、CLI 或网络。
set -euo pipefail
source "$1"
shift
"""
HEAD = "1" * 40
DIGEST = "2" * 64


@unittest.skipUnless(
    shutil.which("jq") and shutil.which("shasum"), "requires jq and shasum"
)
class CommitReviewTests(unittest.TestCase):
    def check_bash(self, body, *args, success=True):
        modern = os.environ.get("BASH_MODERN", "bash")
        legacy = os.environ.get("BASH32", "/bin/bash")
        compatible = GUARDS.with_name("commit-review_compatible.sh")
        baseline = None
        for shell, library in (
            (modern, GUARDS),
            (legacy, compatible),
            (legacy, GUARDS),
        ):
            result = subprocess.run(
                [shell, "-c", PRELUDE + body, "_", str(library), *args],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=10,
            )
            self.assertEqual(
                result.returncode == 0, success, (shell, library, result.stderr)
            )
            observed = result.returncode, result.stdout, result.stderr
            if baseline is None:
                baseline = observed
            else:
                self.assertEqual(observed, baseline, (shell, library))
        return result

    def test_scope_is_per_repository_and_ordered(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "scope.json"
            data = {
                "a": {"repo": "/one", "base": HEAD, "files": {"a": DIGEST}},
                "b": {"repo": "/one", "base": HEAD, "files": {"old": "-"}},
                "c": {"repo": "/two", "base": HEAD, "files": {"c": DIGEST}},
            }
            path.write_text(json.dumps(data) + "\n")
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            body = r"""
# 使用调用方实际的命令替换，检查错误能否传到外层。
plan=$(_cr_plan "$@")
printf '%s\n' "$plan"
"""
            first = json.loads(
                self.check_bash(body, path, digest, "a", "a", "b").stdout
            )
            self.assertEqual(first["before"], {"a": DIGEST, "old": "-"})
            self.assertEqual(first["target"], {"a": DIGEST})
            self.assertEqual(first["after"], {"old": "-"})
            last = json.loads(self.check_bash(body, path, digest, "b", "a", "b").stdout)
            self.assertEqual(last["prior"], [first["target"]])
            self.assertEqual(last["before"], first["after"])
            self.assertEqual(last["after"], {})
            only = json.loads(self.check_bash(body, path, digest, "c", "c").stdout)
            self.assertEqual(only["target"], {"c": DIGEST})
            self.check_bash(body, path, digest, "a", "a", success=False)
            self.check_bash(body, path, digest, "a", "a", "b", "c", success=False)
            self.check_bash(body, path, DIGEST, "a", "a", "b", success=False)
            path.write_bytes(path.read_bytes() + b"\x00")
            self.check_bash(body, path, digest, "a", "a", "b", success=False)
            data["b"]["files"] = {"a": "-"}
            path.write_text(json.dumps(data))
            self.check_bash(body, path, digest, "a", "a", "b", success=False)
            self.check_bash(
                body,
                path,
                hashlib.sha256(path.read_bytes()).hexdigest(),
                "a",
                "a",
                "b",
                success=False,
            )

    def test_manifest_requires_one_json_document(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "scope.json"
            document = json.dumps(
                {"a": {"repo": "/one", "base": HEAD, "files": {"a": DIGEST}}}
            )
            path.write_text(document + "\n" + document + "\n")
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            self.check_bash('_cr_plan "$@"', path, digest, "a", "a", success=False)

    def test_start_checks_prior_commit_and_rechecks_after_confirmation(self):
        body = r"""
# 伪造只读查询和终端输入。只有上一笔路径、唯一父提交和剩余工作树正确才会成功。
OPENAI_API_KEY=fixture
OPENAI_BASE_URL=fixture
repo=$1
fixture_parent=$2
observed=$3
change=$4
confirmed=no
_cr_git() {
    case "$1" in
        rev-parse)
            if [[ $2 == --show-toplevel ]]
            then
                printf '%s\n' "$repo"
            elif [[ $3 == HEAD ]]
            then
                printf '%s\n' current
            else
                printf '%s\n' "$fixture_parent"
            fi
            ;;
        branch)
            printf '%s\n' main
            ;;
        status)
            printf ' D old\0'
            if [[ $confirmed == yes && $change == yes ]]
            then
                printf '?? extra\0'
            fi
            ;;
        log)
            printf '%s\n' "$fixture_parent"
            ;;
        diff-tree)
            printf '%s\0' "$observed"
            ;;
        *)
            return 1
            ;;
    esac
}
_cr_confirm() {
    [[ $1 == STAGE ]]
    confirmed=yes
}
review_start "$repo/scope.json" "$5" main second first second
[[ $confirmed == yes ]]
printf '%s\n' "$CR_PATHS"
"""
        with tempfile.TemporaryDirectory() as tmp:
            previous = Path(tmp) / "a"
            previous.write_bytes(b"first")
            digest = hashlib.sha256(previous.read_bytes()).hexdigest()
            path = Path(tmp) / "scope.json"
            path.write_text(
                json.dumps(
                    {
                        "first": {"repo": tmp, "base": HEAD, "files": {"a": digest}},
                        "second": {"repo": tmp, "base": HEAD, "files": {"old": "-"}},
                    }
                )
            )
            checksum = hashlib.sha256(path.read_bytes()).hexdigest()
            output = self.check_bash(body, tmp, HEAD, "a", "no", checksum).stdout
            self.assertEqual(json.loads(output.splitlines()[-1]), ["old"])
            self.check_bash(body, tmp, "other", "a", "no", checksum, success=False)
            self.check_bash(body, tmp, HEAD, "b", "no", checksum, success=False)
            self.check_bash(body, tmp, HEAD, "a", "yes", checksum, success=False)
            previous.write_bytes(b"changed")
            self.check_bash(body, tmp, HEAD, "a", "no", checksum, success=False)

    def test_stage_and_later_checks_require_same_snapshot(self):
        body = r"""
# 模拟审阅前后观察到的暂存指纹和工具回执，不打开分页器或连接外部服务。
CR_PATHS='["a"]'
_CR_HEAD=old
_cr_ref() {
    [[ $1 == old ]]
}
_cr_fingerprint() {
    printf '%s\n' "$fingerprint"
}
fingerprint=initial
review_staged "$1"
fingerprint=$2
review_branch "$3"
"""
        staged = '{"ok":true,"staged_paths":["a"]}'
        passed = '{"passed":true}'
        self.check_bash(body, staged, "initial", passed)
        self.check_bash(body, staged, "changed", passed, success=False)
        self.check_bash(body, staged, "initial", '{"passed":false}', success=False)
        for bad in (
            '{"ok":false,"staged_paths":["a"]}',
            '{"ok":true,"staged_paths":["b"]}',
        ):
            self.check_bash(body, bad, "initial", passed, success=False)

    def test_initial_tree_remaining_and_empty(self):
        body = r"""
# 用合成的 NUL 状态模拟工作树，不执行 Git。
CR_REPO=$1
_cr_git() {
    printf '%b' "$records"
}
records=$2
_cr_tree "$3"
"""
        with tempfile.TemporaryDirectory() as tmp:
            data = b"new\n"
            (Path(tmp) / "a").write_bytes(data)
            digest = hashlib.sha256(data).hexdigest()
            files = json.dumps({"a": digest, "old": "-"})
            self.check_bash(body, tmp, r"?? a\0 D old\0", files)
            self.check_bash(body, tmp, "", "{}")
            self.check_bash(body, tmp, r" D old\0", '{"old":"-"}')
            for bad in (
                r"A  a\0 D old\0",
                r"?? a\0",
                r"?? a\0 M old\0",
                r"?? a\0 D old\0?? extra\0",
            ):
                with self.subTest(bad=bad):
                    self.check_bash(body, tmp, bad, files, success=False)
            (Path(tmp) / "a").write_bytes(b"changed")
            self.check_bash(body, tmp, r"?? a\0 D old\0", files, success=False)

    def test_draft_is_bound_to_reviewed_snapshot(self):
        body = r"""
# 输入全部为合成值，只验证候选与数据转换。替换终端提示及只读 Git 查询。
_CR_BRANCH=main
_CR_HEAD=$1
_CR_SHA=$2
_CR_PLAN='{"target":{"a":"-"}}'
_cr_confirm() {
    [[ $1 == MESSAGE ]]
}
_cr_reviewed() {
    printf '%s\n' "$CR_MESSAGE" "$CR_PAYLOAD"
}
review_draft "$3"
"""
        snap = {"branch": "main", "head_oid": HEAD, "staged_sha256": DIGEST}
        msg = 'feat: 合成消息\n\n保留引号 "值" = 甲\n\n'
        draft = {
            "ok": True,
            "adoptable": True,
            "message": msg,
            "snapshot": snap,
            "staged_path_count": 1,
            "review_notes": [],
        }
        result = self.check_bash(body, HEAD, DIGEST, json.dumps(draft))
        text, payload = result.stdout.splitlines()[-2:]
        self.assertEqual(json.loads(text), msg)
        self.assertEqual(
            json.loads(payload), {"message": msg, "expected_snapshot": snap}
        )
        for diff in (
            {"ok": False},
            {"adoptable": False},
            {"staged_path_count": 2},
            {"snapshot": snap | {"branch": "other"}},
            {"snapshot": snap | {"head_oid": "3" * 40}},
            {"snapshot": snap | {"staged_sha256": "4" * 64}},
        ):
            with self.subTest(diff=diff):
                self.check_bash(
                    body, HEAD, DIGEST, json.dumps(draft | diff), success=False
                )

    def test_result_reports_partial_commit_and_checks_actual_state(self):
        body = r"""
# 仅处理模拟回执。以固定观测替代仓库回读，验证剩余工作树检查没有跳过。
CR_PAYLOAD='{"message":"docs: 说明\n"}'
CR_PATHS='["a"]'
_CR_PLAN='{"target":{"a":"-"},"after":{}}'
_CR_AFTER='{}'
_CR_HEAD=old
_cr_ref() {
    [[ $1 == new ]]
}
_cr_git() {
    # 模拟工具成功后本地仓库返回的分支与状态。
    [[ $* == "status --short --branch --untracked-files=all" ]]
    printf '%s\n' '## main'
}
_cr_commit() {
    [[ $1 == new && $2 == old && $3 == '{"a":"-"}' ]]
}
_cr_tree() {
    [[ $1 == '{}' ]]
}
review_result "$1"
"""
        result = {
            "ok": True,
            "committed": True,
            "commit_oid": "new",
            "message": "docs: 说明",
            "paths": ["a"],
            "status": ["## main"],
        }
        self.assertIn("剩余 0", self.check_bash(body, json.dumps(result)).stdout)
        partial = self.check_bash(body, '{"committed":true,"ok":false}', success=False)
        self.assertIn("提交已发生", partial.stderr)
        for diff in (
            {"paths": ["b"]},
            {"commit_oid": "unexpected"},
            {"message": "other"},
            {"status": ["## main", "?? extra"]},
            {"committed": False},
        ):
            with self.subTest(diff=diff):
                self.check_bash(body, json.dumps(result | diff), success=False)

    def test_prior_batches_checked_newest_first_and_empty_history(self):
        body = r"""
_CR_HEAD=head
_CR_BEFORE='{}'
_cr_ref() { :; }
_cr_tree() { :; }
_cr_git() { printf '%s\n' "${3%^}-parent"; }
_cr_commit() { printf '%s %s\n' "$1" "$3"; }
_CR_BASE=head
_CR_PLAN='{"prior":[]}'
_cr_before
_CR_BASE=head-parent-parent
_CR_PLAN='{"prior":[{"one":"-"},{"two":"-"}]}'
_cr_before
"""
        result = self.check_bash(body)
        self.assertEqual(result.stdout, 'head {"two":"-"}\nhead-parent {"one":"-"}\n')
