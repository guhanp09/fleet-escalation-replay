"""Single-turn ADK bridge for local Qwen structured tool selection."""

import asyncio
import json
import re
import urllib.request

from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_response import LlmResponse
from google.genai import types


def route(model, question, tools):
    match = re.search(r"\bday\s+(\d{1,2})\b", question.lower())
    day = int(match.group(1)) if match else None
    if day is None:
        tools = {name: tool for name, tool in tools.items() if name != "daily_load"}
    names = list(tools)
    schema = {
        "type": "object",
        "additionalProperties": False,
        "properties": {"tool": {"type": "string", "enum": names}},
        "required": ["tool"],
    }
    choices = "\n".join(k + " — " + v.description for k, v in tools.items())
    prompt = (
        "Select the single evidence tool that can answer the operations question. "
        "For an unsupported purchasing decision select the limitations tool.\n"
        + choices
        + "\nQuestion: "
        + question
    )
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "format": schema,
        "think": False,
        "stream": False,
        "options": {"num_ctx": 4096, "num_predict": 100, "temperature": 0, "seed": 42},
    }
    req = urllib.request.Request(
        "http://127.0.0.1:11434/api/chat",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=25) as reply:
        choice = json.loads(json.load(reply)["message"]["content"])
    if choice["tool"] not in names:
        raise ValueError("Unknown route")
    return choice["tool"], ({"day": day} if choice["tool"] == "daily_load" else {})


class LocalSelector(BaseLlm):
    async def generate_content_async(self, llm_request, stream=False):
        if len(llm_request.contents) != 1 or llm_request.contents[0].role != "user":
            raise ValueError("Single-turn evidence selection only")
        question = llm_request.contents[0].parts[0].text
        name, args = await asyncio.to_thread(
            route, self.model, question, llm_request.tools_dict
        )
        part = types.Part.from_function_call(name=name, args=args)
        yield LlmResponse(content=types.Content(role="model", parts=[part]))
