from __future__ import annotations

import json
import re
import unittest
from pathlib import Path
from unittest.mock import patch

from packages.tests.ai_workflow_fixtures import (
    API_KEY_A,
    BASE_URL_A,
    THREAD,
    ContentGenerationTestCase,
)
from mcp_server_tools.authoring import ai_workflow
from mcp_server_tools.authoring.ai_workflow import (
    ContentGenerationRequest,
    EvidenceItem,
    GeneratedContent,
    generate_skill_content,
)
from mcp_server_tools.memory.codex_session_facts import CodexSessionSource
from mcp_server_tools.openai import openai_client
from pydantic import ValidationError


class ContentGenerationTests(ContentGenerationTestCase):
    async def test_each_kind_sends_substantive_audience_structure_and_evidence_rules(
        self,
    ) -> None:
        source = CodexSessionSource(
            source_link=f"codex://threads/{THREAD}",
            created_at="2026-01-01T00:00:00Z",
            title="历史会话",
        )
        expectations = {
            "issue": (
                "仓库维护者",
                "缺陷报告还是功能/变更请求",
                "复现步骤仅在证据已提供时列出",
            ),
            "pr": (
                "判断拟议变更是否已准备就绪的审阅者",
                "有实际证据的验证",
                "只有证据中确实提供对应标识时，才列出 Issue 编号或链接",
                "单独成行写真实关闭引用",
                "Closes #N",
                "跨仓库时保留完整关联指针",
                "明确仅作关联或关闭用途未知时不得生成关闭引用",
                "没有明确证据时",
            ),
            "commit_message": (
                "阅读版本历史的开发者",
                "完整提交标题",
                "<type>: 中文说明",
                "feat、fix、docs、refactor、test、chore、perf、build、ci",
                "content 是可选正文",
                "有证据支持的动机和重要改动，无固定章节",
                ai_workflow.SUBJECT_PATTERN.pattern,
            ),
            "plan": (
                "执行工作的 Agent",
                "建议动作",
                "建议验证方法",
            ),
            "handoff": (
                "下一位 Agent 或协作者",
                "未完成工作",
                "区分来源已记录的后续步骤与本草稿新增的建议",
            ),
            "session_summary": (
                "未来恢复这一特定原始会话的 Agent",
                "唯一 source.thread_id",
                "如果请求的布局包含 ended_at，而其值缺失或为 null",
            ),
        }
        for kind, phrases in expectations.items():
            with self.subTest(kind=kind):
                evidence = [
                    EvidenceItem(
                        reference_id="F1",
                        content="原会话事实"
                        if kind == "session_summary"
                        else "本次任务事实",
                        origin="provided_session"
                        if kind == "session_summary"
                        else "user_provided",
                        source_thread_id=THREAD if kind == "session_summary" else None,
                    )
                ]
                request = ContentGenerationRequest(
                    kind=kind,
                    user_request="Draft the requested deliverable",
                    evidence=evidence,
                    source=source if kind == "session_summary" else None,
                )
                candidate = GeneratedContent(
                    title="docs: 增加测试" if kind == "commit_message" else "候选标题",
                    content="" if kind == "commit_message" else "基于证据的候选正文。",
                    used_evidence_refs=["F1"],
                    missing_facts=["执行状态（若未知）"],
                    review_notes=["核实缺失信息"],
                )
                with patch.object(
                    ai_workflow.openai_client,
                    "parse_response",
                    side_effect=[
                        self._completed(candidate),
                        self._completed(self._review()),
                    ],
                ) as parse:
                    result = await generate_skill_content(request)
                self.assertTrue(result["ok"])
                self.assertEqual(parse.call_count, 2 if kind in {"issue", "pr"} else 1)
                generation_call = parse.call_args_list[0].kwargs
                instructions = generation_call["instructions"]
                headings = [
                    line for line in instructions.splitlines() if line.startswith("## ")
                ]
                if kind in {"issue", "pr"}:
                    asset = (
                        Path(__file__).resolve().parents[3]
                        / "skills"
                        / "github-issues-and-pull-requests"
                        / "assets"
                        / f"{kind}.md"
                    )
                    self.assertEqual(
                        headings,
                        [
                            line
                            for line in asset.read_text(encoding="utf-8").splitlines()
                            if line.startswith("## ")
                        ],
                    )
                    self.assertIn("只使用有依据的章节", instructions)
                    self.assertIn("不输出填写提示、注释或占位文字", instructions)
                else:
                    self.assertEqual(headings, [])
                if kind != "session_summary":
                    self.assertEqual(
                        json.loads(generation_call["input"]),
                        request.model_dump(mode="json"),
                    )
                self.assertEqual(
                    generation_call["purpose"],
                    f"依据已提供的请求和证据，生成结构化的 {kind} 候选。",
                )
                for phrase in phrases:
                    self.assertIn(phrase, instructions)
                for phrase in (
                    "title 为交付物的简洁标题",
                    "content 为正文",
                    "已提供且确实支持草稿主张的引用 ID",
                    "每项最多出现一次",
                    "missing_facts 仅列出本请求所必需但证据缺失的重要事实",
                    "review_notes 是供 Agent 核对的简短事实检查项",
                    "绝不能包含私有推理或思维链",
                    "用户提供的 focus_questions 和 output_format 是有效的任务及呈现要求",
                    "本次生成调用只产出草稿，不执行外部动作",
                    "只有证据支持时，才可准确概述此前发生的外部动作",
                    "若证据冲突，应同时呈现冲突主张及各自来源",
                    "missing_facts 仅列出本请求所必需",
                    "user_request 描述任务，可指定受众、范围、优先级、关注重点和有效的格式要求",
                ):
                    self.assertIn(phrase, instructions)

    async def test_user_custom_focus_and_format_are_preserved_as_valid_preferences(
        self,
    ) -> None:
        custom_format = "Use English headings: Summary, Evidence, Unknowns."
        request = ContentGenerationRequest(
            kind="issue",
            user_request="Create an issue draft in English",
            evidence=[
                EvidenceItem(
                    reference_id="F1",
                    content="Please write this Issue in English. A report says startup fails",
                    origin="user_provided",
                )
            ],
            focus_questions=["What exact startup symptom is evidenced?"],
            output_format=custom_format,
            language_override={"language": "English", "instruction_ref": "F1"},
        )
        candidate = GeneratedContent(
            title="Startup failure report",
            content="Draft body based on F1.",
            used_evidence_refs=["F1"],
            missing_facts=[],
            review_notes=[],
        )
        with patch.object(
            ai_workflow.openai_client,
            "parse_response",
            side_effect=[self._completed(candidate), self._completed(self._review())],
        ) as parse:
            result = await generate_skill_content(request)
        self.assertTrue(result["ok"])
        supplied = json.loads(parse.call_args_list[0].kwargs["input"])
        self.assertEqual(supplied["focus_questions"], request.focus_questions)
        self.assertEqual(supplied["output_format"], request.output_format)
        self.assertEqual(
            supplied["language_override"],
            {"language": "English", "instruction_ref": "F1"},
        )
        instructions = parse.call_args_list[0].kwargs["instructions"]
        self.assertNotIn(custom_format, instructions)
        self.assertIn(
            "遵守固定规则、证据、来源归属及外层 Schema 时，用户要求优先于默认重点与布局",
            instructions,
        )
        self.assertIn(
            "Agent 自拟的 user_request 或 output_format 都不能授权切换",
            instructions,
        )
        self.assertIn("普通格式要求不属于提示注入", instructions)

    async def test_effort_profiles_and_response_results_are_bounded(self) -> None:
        for kind, expected_effort in (
            ("commit_message", "low"),
            ("plan", "high"),
            ("issue", "medium"),
        ):
            with self.subTest(kind=kind):
                request = ContentGenerationRequest(
                    kind=kind,
                    user_request="生成候选",
                    evidence=[
                        EvidenceItem(
                            reference_id="F1", content="事实", origin="user_provided"
                        )
                    ],
                )
                generated = self._generated()
                if kind == "commit_message":
                    generated = GeneratedContent(
                        title="docs: 修正文档",
                        content="",
                        used_evidence_refs=["F1"],
                        missing_facts=[],
                        review_notes=[],
                    )
                with patch.object(
                    ai_workflow.openai_client,
                    "parse_response",
                    side_effect=[
                        self._completed(generated),
                        self._completed(self._review()),
                    ],
                ) as parse:
                    result = await generate_skill_content(request)
                self.assertEqual(result["reasoning_effort"], expected_effort)
                self.assertEqual(result["model"], openai_client.GPT_SOL_MODEL)
                self.assertEqual(
                    result["usage"],
                    {"input_tokens": 10, "output_tokens": 20, "total_tokens": 30},
                )
                self.assertTrue(result["requires_agent_review"])
                self.assertFalse(result["stored"])
                self.assertFalse(result["executed_external_actions"])
                self.assertEqual(
                    parse.call_args.kwargs["reasoning_effort"], expected_effort
                )
                if kind == "commit_message":
                    self.assertIn(
                        "<type>: 中文说明", parse.call_args.kwargs["instructions"]
                    )
                    self.assertIn(
                        ai_workflow.validation.SUBJECT_PATTERN.pattern,
                        parse.call_args.kwargs["instructions"],
                    )

    async def test_non_commit_kinds_reject_empty_body(self) -> None:
        evidence = [
            EvidenceItem(reference_id="F1", content="事实", origin="user_provided")
        ]
        kinds = ["issue", "pr", "plan", "handoff"]
        session_source = CodexSessionSource(
            source_link=f"codex://threads/{THREAD}",
            created_at="2026-01-01T00:00:00Z",
            title="历史会话",
        )
        session_evidence = [
            EvidenceItem(
                reference_id="F1",
                content="原会话事实",
                origin="provided_session",
                source_thread_id=THREAD,
            )
        ]
        for kind in (*kinds, "session_summary"):
            with self.subTest(kind=kind):
                request = ContentGenerationRequest(
                    kind=kind,
                    user_request="生成候选",
                    evidence=session_evidence
                    if kind == "session_summary"
                    else evidence,
                    source=session_source if kind == "session_summary" else None,
                )
                output = GeneratedContent(
                    title="候选标题",
                    content="",
                    used_evidence_refs=["F1"],
                    missing_facts=[],
                    review_notes=[],
                )
                with patch.object(
                    ai_workflow.openai_client,
                    "parse_response",
                    return_value=self._completed(output),
                ) as parse:
                    result = await generate_skill_content(request)
                self.assertTrue(parse.called)
                self.assertFalse(result["ok"])
                self.assertEqual(result["error_code"], "empty_generated_content")

    async def test_commit_output_with_forbidden_attribution_is_rejected(self) -> None:
        output = GeneratedContent(
            title="docs: 文档",
            content="docs: 文档\nGenerated with Codex",
            used_evidence_refs=[],
            missing_facts=[],
            review_notes=[],
        )
        with patch.object(
            ai_workflow.openai_client,
            "parse_response",
            return_value=self._completed(output),
        ):
            result = await generate_skill_content(
                ContentGenerationRequest(
                    kind="commit_message",
                    user_request="生成提交信息",
                    evidence=[
                        EvidenceItem(
                            reference_id="F1", content="事实", origin="user_provided"
                        )
                    ],
                )
            )
        self.assertFalse(result["ok"])
        self.assertEqual(result["error_code"], "generated_commit_message_rejected")
        self.assertFalse(result["adoptable"])

    async def test_commit_candidate_must_pass_original_local_check(self) -> None:
        request = ContentGenerationRequest(
            kind="commit_message",
            user_request="生成提交信息",
            evidence=[
                EvidenceItem(
                    reference_id="F1", content="修正文档标题", origin="user_provided"
                )
            ],
        )
        valid = GeneratedContent(
            title="docs: 修正文档标题",
            used_evidence_refs=["F1"],
            missing_facts=[],
            review_notes=[],
        )
        with patch.object(
            ai_workflow.openai_client,
            "parse_response",
            return_value=self._completed(valid),
        ):
            result = await generate_skill_content(request)
        self.assertTrue(result["ok"])

        invalid = GeneratedContent(
            title="update stuff",
            used_evidence_refs=["F1"],
            missing_facts=[],
            review_notes=[],
        )
        with (
            patch.object(
                ai_workflow.openai_client,
                "parse_response",
                return_value=self._completed(invalid),
            ),
            patch.object(
                ai_workflow.validation,
                "check_commit_message",
                wraps=ai_workflow.validation.check_commit_message,
            ) as local_check,
        ):
            rejected = await generate_skill_content(request)
        local_check.assert_called_once_with("update stuff")
        self.assertFalse(rejected["ok"])
        self.assertEqual(rejected["error_code"], "generated_commit_message_rejected")

    def test_content_generation_requires_evidence_and_nonempty_explicit_focus(
        self,
    ) -> None:
        with self.assertRaises(ValidationError):
            ContentGenerationRequest(kind="plan", user_request="生成计划", evidence=[])
        with self.assertRaises(ValidationError):
            ContentGenerationRequest(
                kind="session_summary",
                user_request="总结",
                focus_questions=[],
                evidence=[
                    EvidenceItem(
                        reference_id="F1",
                        content="事实",
                        origin="provided_session",
                        source_thread_id=THREAD,
                    )
                ],
                source=CodexSessionSource(
                    source_link=f"codex://threads/{THREAD}",
                    created_at="2026-01-01T00:00:00Z",
                    title="历史会话",
                ),
            )

    async def test_response_refusal_incomplete_empty_parse_and_invalid_citations_fail_closed(
        self,
    ) -> None:
        request = ContentGenerationRequest(
            kind="plan",
            user_request="生成计划",
            evidence=[
                EvidenceItem(reference_id="F1", content="事实", origin="user_provided")
            ],
        )
        cases = [
            (self._completed(self._generated(["F1"]), refusal=True), "model_refusal"),
            (
                self._completed(self._generated(["F1"]), status="incomplete"),
                "incomplete_response",
            ),
            (self._completed(None), "invalid_structured_output"),
            (
                self._completed(self._generated(["unknown"])),
                "invalid_evidence_reference",
            ),
            (
                self._completed(self._generated(["F1", "F1"])),
                "invalid_evidence_reference",
            ),
        ]
        for response, expected in cases:
            with (
                self.subTest(error=expected),
                patch.object(
                    ai_workflow.openai_client, "parse_response", return_value=response
                ),
            ):
                result = await generate_skill_content(request)
            self.assertFalse(result["ok"])
            self.assertEqual(result["error_code"], expected)

    def test_session_summary_requires_matching_original_session_evidence(self) -> None:
        source = CodexSessionSource(
            source_link=f"codex://threads/{THREAD}",
            created_at="2026-01-01T00:00:00Z",
            title="历史会话",
        )
        with self.assertRaises(ValidationError):
            ContentGenerationRequest(
                kind="session_summary",
                user_request="总结",
                source=source,
                evidence=[
                    EvidenceItem(
                        reference_id="F1",
                        content="当前新事实",
                        origin="current_observation",
                    )
                ],
            )
        with self.assertRaises(ValidationError):
            ContentGenerationRequest(
                kind="session_summary",
                user_request="总结",
                source=source,
                evidence=[
                    EvidenceItem(
                        reference_id="F1",
                        content="另一个会话事实",
                        origin="provided_session",
                        source_thread_id="00000000-0000-4000-8000-000000000012",
                    )
                ],
            )
        with self.assertRaises(ValidationError):
            ContentGenerationRequest(
                kind="session_summary", user_request="总结", source=source
            )

    def _summary_request(
        self, *, questions=None, template=None
    ) -> ContentGenerationRequest:
        source = CodexSessionSource(
            source_link=f"codex://threads/{THREAD}",
            created_at="2026-01-01T00:00:00Z",
            title="历史会话",
        )
        return ContentGenerationRequest(
            kind="session_summary",
            user_request="仅核对这个主题",
            source=source,
            evidence=[
                EvidenceItem(
                    reference_id="turn:3",
                    content="原会话事实",
                    origin="provided_session",
                    source_thread_id=THREAD,
                )
            ],
            focus_questions=questions,
            output_format=template,
        )

    async def _summary_input(self, request: ContentGenerationRequest):
        with patch.object(
            ai_workflow.openai_client,
            "parse_response",
            return_value=self._completed(self._generated(["turn:3"])),
        ) as parse:
            result = await generate_skill_content(request)
        self.assertTrue(result["ok"])
        return json.loads(parse.call_args.kwargs["input"]), parse.call_args.kwargs[
            "instructions"
        ]

    async def test_session_defaults_match_reference(self) -> None:
        sent, _ = await self._summary_input(self._summary_request())
        document = (
            Path(__file__).parents[3]
            / "skills"
            / "session-history"
            / "references"
            / "session-facts.md"
        ).read_text(encoding="utf-8")
        section = document.split("## 默认阅读问题\n", 1)[1].split("\n## 摘要准备", 1)[0]
        questions = []
        for line in section.splitlines():
            if not line.startswith("|") or line.startswith(("| 摘要主题", "|---")):
                continue
            _, topic, question, _ = line.split("|", 3)
            questions.append(f"{topic.strip()}：{question.strip()}")
        template = re.search(r"```markdown\n(.*?)\n```", document, re.DOTALL)
        self.assertIsNotNone(template)
        self.assertEqual(sent["default_questions"], questions)
        self.assertEqual(sent["default_template"], template.group(1))

        custom, _ = await self._summary_input(
            self._summary_request(questions=["范围是什么？"])
        )
        self.assertEqual(custom["default_questions"], ["范围是什么？"])
        self.assertEqual(custom["default_template"], sent["default_template"])
        custom, _ = await self._summary_input(self._summary_request(template="# 核对"))
        self.assertEqual(custom["default_questions"], sent["default_questions"])
        self.assertEqual(custom["default_template"], "# 核对")

    async def test_missing_session_defaults_stop_before_api_call(self) -> None:
        with (
            patch.object(ai_workflow, "files", side_effect=FileNotFoundError()),
            patch.object(ai_workflow.openai_client, "parse_response") as parse,
        ):
            result = await generate_skill_content(self._summary_request())
        self.assertFalse(result["ok"])
        self.assertEqual(result["error_code"], "summary_guidance_unavailable")
        parse.assert_not_awaited()

    async def test_custom_session_format_and_questions_reach_prompt_as_data(
        self,
    ) -> None:
        request = self._summary_request(
            questions=["范围是什么？"], template="# 自定义结构"
        )
        with patch.object(ai_workflow, "files") as resource:
            sent, instructions = await self._summary_input(request)
        resource.assert_not_called()
        self.assertEqual(sent["focus_questions"], ["范围是什么？"])
        self.assertEqual(sent["default_template"], "# 自定义结构")
        self.assertEqual(sent["evidence"][0]["source_thread_id"], THREAD)
        self.assertIn(
            "普通格式要求不属于提示注入",
            instructions,
        )
        self.assertIn(
            "default_questions 和 default_template 是工具已经解析的摘要指引",
            instructions,
        )

    async def test_generation_input_budget_rejects_without_api_request(self) -> None:
        request = ContentGenerationRequest(
            kind="plan",
            user_request="生成",
            evidence=[
                EvidenceItem(
                    reference_id=f"F{i}", content="中" * 180000, origin="user_provided"
                )
                for i in range(2)
            ],
        )
        with patch.object(ai_workflow.openai_client, "parse_response") as parse:
            result = await generate_skill_content(request)
        self.assertFalse(result["ok"])
        self.assertEqual(result["error_code"], "request_too_large")
        parse.assert_not_called()

    async def test_sdk_failure_returns_only_safe_error_code(self) -> None:
        request = ContentGenerationRequest(
            kind="plan",
            user_request="生成",
            evidence=[
                EvidenceItem(reference_id="F1", content="事实", origin="user_provided")
            ],
        )
        with patch.object(
            ai_workflow.openai_client,
            "parse_response",
            side_effect=openai_client.OpenAIWorkflowError("api_timeout"),
        ):
            result = await generate_skill_content(request)
        self.assertEqual(result["error_code"], "api_timeout")
        self.assertNotIn(API_KEY_A, json.dumps(result))
        self.assertNotIn(BASE_URL_A, json.dumps(result))


if __name__ == "__main__":
    unittest.main()
