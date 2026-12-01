"""Offline model/adapter regressions. Run with unittest, without Flask fixtures."""
import asyncio
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock
from types import SimpleNamespace
from uuid import uuid4

import httpx
from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage, SystemMessage, ToolMessage

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from internal.core.language_model.language_model_manager import LanguageModelManager
from internal.core.language_model.providers.openai.chat import Chat


def response_output(text="测试答案"):
    return [{"type": "message", "id": "msg_1", "role": "assistant", "status": "completed",
             "content": [{"type": "output_text", "text": text, "annotations": []}]}]


class ResponsesAdapterTests(unittest.TestCase):
    def model(self, handler, **kwargs):
        client = httpx.Client(transport=httpx.MockTransport(handler))
        self.addCleanup(client.close)
        return Chat(model="gpt-6.1-terra", api_key="unit-test-only", base_url="https://example.test/v1",
                    http_client=client, async_client=Mock(), max_tokens=8192, **kwargs)

    def test_nonstream_request_uses_responses_and_drops_old_sampling(self):
        def handler(request):
            self.assertEqual(request.url.path, "/v1/responses")
            payload = json.loads(request.content)
            self.assertEqual(payload["model"], "gpt-6.1-terra")
            self.assertEqual(payload["max_output_tokens"], 8192)
            self.assertEqual(payload["reasoning"], {"effort": "low"})
            self.assertFalse(payload["store"])
            self.assertNotIn("temperature", payload)
            self.assertNotIn("top_p", payload)
            return httpx.Response(200, json={"status": "completed", "output": response_output()})
        model = self.model(handler, temperature=0.8, top_p=0.9, reasoning_effort="low")
        self.assertEqual(model.invoke([HumanMessage("你好")]).content, "测试答案")

    def test_html_from_wrong_api_base_has_actionable_error(self):
        for name in ("gpt-6.1-terra", "gpt-4o-mini"):
            model = self.model(lambda request: httpx.Response(200, text="<html>not an API</html>",
                                                            headers={"Content-Type": "text/html"}))
            model.model_name = name
            with self.assertRaisesRegex(ValueError, "基础地址"):
                model.invoke("hello")

    def test_stream_text_and_named_sse_events(self):
        def handler(request):
            self.assertTrue(json.loads(request.content)["stream"])
            events = [
                {"type": "response.output_text.delta", "delta": "你好"},
                {"type": "response.output_text.delta", "delta": "世界"},
                {"type": "response.completed", "response": {"status": "completed", "output": response_output("你好世界")}},
            ]
            body = "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events)
            return httpx.Response(200, text=body, headers={"Content-Type": "text/event-stream"})
        chunks = list(self.model(handler).stream("你好"))
        gathered = chunks[0]
        for chunk in chunks[1:]:
            gathered += chunk
        self.assertEqual(gathered.content, "你好世界")
        self.assertEqual(gathered.additional_kwargs["responses_output"], response_output("你好世界"))

    def test_tool_stream_and_reasoning_replay(self):
        reasoning = {"id": "rs_1", "type": "reasoning", "summary": [], "encrypted_content": "test-reasoning"}
        call = {"type": "function_call", "id": "fc_1", "call_id": "call_1", "name": "weather", "arguments": '{"city":"北京"}'}
        def handler(request):
            payload = json.loads(request.content)
            self.assertEqual(payload["tools"][0]["type"], "function")
            self.assertEqual(payload["tools"][0]["name"], "weather")
            events = [
                {"type": "response.output_item.added", "output_index": 1, "item": {**call, "arguments": ""}},
                {"type": "response.function_call_arguments.delta", "output_index": 1, "delta": '{"city":'},
                {"type": "response.function_call_arguments.delta", "output_index": 1, "delta": '"北京"}'},
                {"type": "response.completed", "response": {"status": "completed", "output": [reasoning, call]}},
            ]
            return httpx.Response(200, text="".join(f"data: {json.dumps(e)}\n\n" for e in events),
                                  headers={"Content-Type": "text/event-stream"})
        model = self.model(handler)
        bound = model.bind_tools([{"name": "weather", "description": "Weather", "parameters": {"type": "object", "properties": {}}}])
        chunks = list(bound.stream("天气"))
        gathered = chunks[0]
        for chunk in chunks[1:]:
            gathered += chunk
        self.assertEqual(gathered.tool_calls[0]["args"], {"city": "北京"})
        payload = model._responses_payload([HumanMessage("天气"), gathered, ToolMessage("晴", tool_call_id="call_1")])
        self.assertEqual(payload["input"][1:3], [reasoning, call])
        self.assertEqual(payload["input"][3]["call_id"], "call_1")

    def test_stream_failure_is_not_silently_successful(self):
        model = self.model(lambda request: httpx.Response(200, text='data: {"type":"response.output_text.delta","delta":"partial"}\n\n',
                                                         headers={"Content-Type": "text/event-stream"}))
        with self.assertRaisesRegex(ValueError, "response.completed"):
            list(model.stream("hello"))

    def test_nonstreaming_model_still_works_in_agent_stream(self):
        model = self.model(lambda request: httpx.Response(200, json={"status": "completed", "output": response_output()}),
                           metadata={"streaming": False})
        self.assertEqual("".join(chunk.content for chunk in model.stream("hello")), "测试答案")

    def test_image_and_tool_history_conversion(self):
        model = self.model(lambda request: httpx.Response(500))
        payload = model._responses_payload([
            SystemMessage("system"),
            HumanMessage(content=[{"type": "text", "text": "图片"}, {"type": "image_url", "image_url": {"url": "https://example.test/image.png"}}]),
            AIMessage(content="", tool_calls=[{"id": "c1", "name": "weather", "args": {}}]),
            ToolMessage("result", tool_call_id="c1"),
        ])
        self.assertEqual(payload["input"][1]["content"][1]["type"], "input_image")
        self.assertEqual(payload["input"][2]["type"], "function_call")
        self.assertEqual(payload["input"][3]["type"], "function_call_output")

    def test_async_invoke_uses_responses(self):
        def handler(request):
            self.assertEqual(request.url.path, "/v1/responses")
            return httpx.Response(200, json={"status": "completed", "output": response_output()})
        model = self.model(handler)
        self.assertEqual(asyncio.run(model.ainvoke("hello")).content, "测试答案")

    def test_legacy_chat_endpoint_preserves_reasoning_content(self):
        def handler(request):
            self.assertEqual(request.url.path, "/v1/chat/completions")
            payload = json.loads(request.content)
            self.assertEqual(payload["messages"][1]["reasoning_content"], "saved-reasoning")
            return httpx.Response(200, json={"id": "chat_1", "model": "kimi-k3", "created": 0, "object": "chat.completion",
                "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": "ok", "reasoning_content": "new-reasoning"}}]})
        model = self.model(handler)
        model.model_name = "kimi-k3"
        result = model.invoke([HumanMessage("hello"), AIMessage("", additional_kwargs={"reasoning_content": "saved-reasoning"},
                                  tool_calls=[{"id": "c1", "name": "weather", "args": {}}]), ToolMessage("ok", tool_call_id="c1")])
        self.assertEqual(result.additional_kwargs["reasoning_content"], "new-reasoning")

    def test_chat_stream_preserves_reasoning_for_tool_followup(self):
        def handler(request):
            events = [
                {"choices": [{"index": 0, "delta": {"role": "assistant", "reasoning_content": "reason-"}, "finish_reason": None}]},
                {"choices": [{"index": 0, "delta": {"reasoning_content": "done", "tool_calls": [{"index": 0, "id": "c1", "type": "function", "function": {"name": "weather", "arguments": "{}"}}]}, "finish_reason": None}]},
            ]
            return httpx.Response(200, text="".join(f"data: {json.dumps(e)}\n\n" for e in events) + 'data: [DONE]\n\n',
                                  headers={"Content-Type": "text/event-stream"})
        model = self.model(handler)
        model.model_name = "kimi-k3"
        chunks = list(model.stream("hello"))
        result = chunks[0]
        for chunk in chunks[1:]:
            result += chunk
        self.assertEqual(result.additional_kwargs["reasoning_content"], "reason-done")
        self.assertEqual(result.tool_calls[0]["id"], "c1")


class CatalogTests(unittest.TestCase):
    def test_tool_after_text_does_not_end_agent_early(self):
        from internal.core.agent.agents.function_call_agent import FunctionCallAgent
        llm = Mock()
        llm.features = []
        llm.stream.return_value = iter([
            AIMessageChunk(content="正在查询"),
            AIMessageChunk(content="", tool_call_chunks=[{"id": "c1", "name": "weather", "args": "{}", "index": 0}]),
        ])
        llm.get_num_tokens_from_messages.return_value = 1
        llm.get_pricing.return_value = (0, 0, 0)
        queue = Mock()
        queue._is_stopped.return_value = False
        agent = SimpleNamespace(llm=llm, agent_queue_manager=queue,
                                agent_config=SimpleNamespace(max_iteration_count=5, tools=[], review_config={"enable": False}))
        state = {"iteration_count": 0, "task_id": uuid4(), "messages": [HumanMessage("天气")]}
        result = FunctionCallAgent._llm_node(agent, state)
        events = [call.args[1].event.value for call in queue.publish.call_args_list]
        self.assertIn("agent_thought", events)
        self.assertNotIn("agent_end", events)
        self.assertEqual(result["messages"][0].tool_calls[0]["name"], "weather")

    def test_selected_reasoning_effort_survives_app_validation(self):
        from internal.service.app_config_service import AppConfigService
        service = AppConfigService(db=Mock(), api_provider_manager=Mock(), builtin_provider_manager=Mock(),
                                   language_model_manager=LanguageModelManager())
        config = service._process_and_validate_model_config({"provider": "openai", "model": "gpt-6.1-terra",
                                                            "parameters": {"reasoning_effort": "high", "max_tokens": 8192}})
        self.assertEqual(config["parameters"]["reasoning_effort"], "high")

    def test_official_catalog_and_saved_config_compatibility(self):
        manager = LanguageModelManager()
        provider = manager.get_provider("openai")
        terra = provider.get_model_entity("gpt-6.1-terra")
        self.assertTrue(terra.attributes["use_responses_api"])
        self.assertEqual(terra.context_window, 1050000)
        self.assertIn("tool_call", terra.features)
        self.assertGreater(len(provider.get_model_entities()), 20)
        moonshot = manager.get_provider("moonshot")
        self.assertNotIn("moonshot-v1-8k", [m.model_name for m in moonshot.get_model_entities()])
        self.assertEqual(moonshot.get_model_entity("moonshot-v1-8k").metadata["catalog_status"], "legacy")
        for provider in manager.get_providers():
            for model in provider.get_model_entities():
                self.assertEqual(model.model_name, model.attributes["model"] if provider.name != "ollama" else model.model_name)


if __name__ == "__main__":
    unittest.main()
