"""The optional selector chooses existing effective advice in one bounded call."""

from __future__ import annotations

import json

import pytest

from soc_agent.contracts import SocCaseOutcomeView
from soc_agent.integrations.trace_agent.selector import JsonLLMTraceQuestionSelector, TraceSelectionError


class Client:
    def __init__(self, answer):
        self.answer = answer
        self.calls = []

    def complete(self, messages, *, model_name):
        self.calls.append((messages, model_name))
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


def outcome(**changes):
    return SocCaseOutcomeView.model_validate(
        {
            "event_summary": "合成事件",
            "security_verdict": "false_positive",
            "closure_status": "closed",
            "evidence_gaps": ["缺少同一账号后续登录记录。", "需要业务负责人确认是否授权。"],
            "prior_analysis_gaps": ["已经被现行经验消除的旧问题"],
            "next_steps": ["查询同一主机相邻时间的进程日志。"],
            **changes,
        }
    )


def test_selects_only_existing_source_indices_and_sends_no_old_analysis_or_raw_logs():
    client = Client(json.dumps({"selections": [{"source": "effective_gap", "source_index": 0, "reason": "可通过登录日志核查"}, {"source": "effective_next_step", "source_index": 0, "reason": "可查询进程日志"}]}))
    selector = JsonLLMTraceQuestionSelector(client=client, model_name="synthetic-model")
    selected = selector.select(outcome(), ["查询同账号/主机相关登录与进程日志，无法确认业务授权"])
    assert [(item.source, item.source_index) for item in selected] == [("effective_gap", 0), ("effective_next_step", 0)]
    assert len(client.calls) == 1
    messages, model_name = client.calls[0]
    assert model_name == "synthetic-model"
    serialized = json.dumps(messages, ensure_ascii=False)
    assert "已经被现行经验消除的旧问题" not in serialized
    assert "不选择" in messages[0]["content"] and "授权" in messages[0]["content"]


@pytest.mark.parametrize(
    "answer",
    [
        '{"selections":[{"source":"effective_gap","source_index":99,"reason":"查日志"}]}',
        '{"selections":[{"source":"operator_question","source_index":0,"reason":"查日志"}]}',
        '{"selections":[{"source":"effective_gap","source_index":0,"reason":"查日志","question":"新增问题"}]}',
        '{"selections":[{"source":"effective_gap","source_index":0,"reason":"查日志"},{"source":"effective_gap","source_index":0,"reason":"重复"}]}',
        '{"selections":[],"selections":[{"source":"effective_gap","source_index":0,"reason":"冲突"}]}',
        "not-json",
        RuntimeError("synthetic secret provider error"),
    ],
)
def test_invalid_or_failed_selector_never_repairs_or_retries(answer):
    client = Client(answer)
    with pytest.raises(TraceSelectionError) as caught:
        JsonLLMTraceQuestionSelector(client=client, model_name="synthetic-model").select(outcome(), ["查询登录日志"])
    assert len(client.calls) == 1
    assert "synthetic secret" not in str(caught.value)


@pytest.mark.parametrize("selected_outcome,capabilities", [(outcome(), []), (outcome(evidence_gaps=[], next_steps=[]), ["查询日志"])])
def test_no_capability_or_no_effective_advice_makes_zero_calls(selected_outcome, capabilities):
    client = Client("not called")
    assert JsonLLMTraceQuestionSelector(client=client, model_name="synthetic-model").select(selected_outcome, capabilities) == []
    assert client.calls == []


def test_selector_bounds_input_and_output_without_clipping_or_new_model_calls():
    client = Client('{"selections":[]}' + " " * 40000)
    with pytest.raises(TraceSelectionError):
        JsonLLMTraceQuestionSelector(client=client, model_name="synthetic-model").select(outcome(), ["查询日志"])
    assert len(client.calls) == 1
    client.calls.clear()
    with pytest.raises(TraceSelectionError):
        JsonLLMTraceQuestionSelector(client=client, model_name="synthetic-model").select(outcome(), ["x" * 20000])
    assert client.calls == []
