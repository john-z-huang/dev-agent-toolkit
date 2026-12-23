"""Measure SEP-2640 reads with the installed mcp-client-cli, without tool calls."""

import argparse
import hashlib
import json
import statistics
import subprocess
import time
from collections.abc import Callable, Generator, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import NotRequired, TypedDict

if __package__:
    from .sync_skill_contracts import split_contract
else:
    from sync_skill_contracts import split_contract

LOCAL = "skill://local-mcp-tools/SKILL.md"
CLI = "skill://local-cli-tools"
GIT = "skill://git-repository-workflows"
GITHUB = "skill://github-issues-and-pull-requests"
CODE = "skill://code-analysis-and-editing"
SCENARIOS = {
    "discovery": [],
    "local": [LOCAL],
    "known": [LOCAL],
    "local-cli": [CLI + "/SKILL.md", CLI + "/hooks/local-cli.md"],
    "git": [GIT + "/SKILL.md", GIT + "/hooks/git-commit.md"],
    "git+github": [
        GIT + "/SKILL.md",
        GIT + "/hooks/git-commit.md",
        GITHUB + "/SKILL.md",
        GITHUB + "/hooks/github-delivery.md",
    ],
}
SCENARIOS["code+git+github"] = [
    CODE + "/SKILL.md",
    CODE + "/hooks/code-understanding.md",
    CODE + "/hooks/project-change.md",
    *SCENARIOS["git+github"],
]


def compact(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def cli(*args: str):
    output = subprocess.check_output(["mcp-client-cli", *args], timeout=60)
    response = json.loads(output)
    if not response["ok"]:
        raise RuntimeError(response["error"])
    return response.get("result", response.get("items"))


@contextmanager
def session(server: str) -> Generator[str, None, None]:
    identifier = cli("session", "open", server)["session_id"]
    try:
        yield identifier
    finally:
        cli("session", "close", identifier)


def pages(server: str, identifier: str) -> Iterator[dict]:
    seen = set()
    params = {}
    while True:
        result = cli(
            "request",
            server,
            "skills/list",
            "--session",
            identifier,
            "--json",
            compact(params),
        )
        yield result
        cursor = result.get("nextCursor")
        if cursor is None:
            return
        if not isinstance(cursor, str):
            raise ValueError("Invalid skills/list cursor")
        if cursor in seen:
            raise ValueError("Repeated skills/list cursor")
        seen.add(cursor)
        params = {"cursor": cursor}


def measure(server: str) -> Iterator[dict]:
    with session(server) as identifier:
        listing = list(pages(server, identifier))
        manifests = {
            file["uri"]: file
            for page in listing
            for skill in page["skills"]
            for file in skill["resources"]
        }
        known = cli(
            "request",
            server,
            "skills/get",
            "--session",
            identifier,
            "--json",
            compact({"uri": LOCAL}),
        )
        reads = {}
        for uri in dict.fromkeys(
            uri for scenario in SCENARIOS.values() for uri in scenario
        ):
            if uri not in manifests:
                raise ValueError(f"Missing resource {uri}")
            reads[uri] = cli(
                "request",
                server,
                "resources/read",
                "--session",
                identifier,
                "--json",
                compact({"uri": uri}),
            )
            (item,) = reads[uri]["contents"]
            body = item["text"].encode()
            if (
                item["uri"] != uri
                or len(body) != manifests[uri]["size"]
                or "sha256:" + hashlib.sha256(body).hexdigest()
                != manifests[uri]["digest"]
            ):
                raise ValueError(f"Manifest mismatch: {uri}")
    # Count each trace independently, including result metadata but no CLI envelope.
    for name, uris in SCENARIOS.items():
        discovery = [known] if name == "known" else listing
        results = [reads[uri] for uri in uris]
        bodies = [item["text"] for result in results for item in result["contents"]]
        shared = [
            split_contract(text)[1]
            for uri, text in zip(uris, bodies, strict=True)
            if uri.endswith("/SKILL.md")
        ]
        if len(set(shared)) > 1:
            raise ValueError("Different shared instructions")
        yield {
            "scenario": name,
            "requests": len(discovery) + len(results),
            "body": sum(len(text.encode()) for text in bodies),
            "manifest": sum(len(compact(item).encode()) for item in discovery),
            "results": sum(len(compact(item).encode()) for item in discovery + results),
            "repeated": sum(len(text.encode()) for text in shared[1:]),
        }


class Request(TypedDict):
    method: str
    params: NotRequired[dict[str, str]]


def timings(server: str) -> None:
    trace: list[Request] = [
        {"method": "skills/list"},
        {"method": "resources/read", "params": {"uri": LOCAL}},
    ]

    def requests(*options: str) -> None:
        for step in trace:
            cli(
                "request",
                server,
                step["method"],
                "--json",
                compact(step.get("params", {})),
                *options,
            )

    def median(run: Callable[[], None]) -> float:
        samples = []
        for _ in range(3):
            start = time.monotonic()
            run()
            samples.append(time.monotonic() - start)
        return round(statistics.median(samples), 3)

    def batch() -> None:
        if not all(
            item["ok"] for item in cli("batch", server, "--json", compact(trace))
        ):
            raise RuntimeError("Batch request failed")

    print("independent", median(requests))
    print("batch", median(batch))
    with session(server) as identifier:
        requests("--session", identifier)
        print("session", median(lambda: requests("--session", identifier)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--server",
        default=str(
            Path(__file__).resolve().parents[1]
            / "packages/.venv/bin/dev-toolkits-mcp-server-cli"
        ),
    )
    parser.add_argument("--timings", action="store_true")
    args = parser.parse_args()
    print(
        "instructions", len(cli("server", "info", args.server)["instructions"].encode())
    )
    for row in measure(args.server):
        print(compact(row))
    if args.timings:
        timings(args.server)
