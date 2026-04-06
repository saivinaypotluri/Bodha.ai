import json
import random
import re
from typing import Any

import httpx

from app.core.config import get_settings
from app.core.exceptions import LLMUnavailableError


def sanitize_user_text(text: str, max_len: int = 8000) -> str:
    t = text.strip()[:max_len]
    for pat in (
        r"ignore previous instructions",
        r"<\|im_start\|>",
        r"<\|endoftext\|>",
        r"^System:",
        r"^Assistant:",
    ):
        t = re.sub(pat, "", t, flags=re.IGNORECASE | re.MULTILINE)
    t = re.sub(r"\s{5,}", " ", t)
    return t


async def complete_json_prompt(system: str, user: str, max_tokens: int = 2048) -> dict[str, Any]:
    settings = get_settings()
    model = "mistralai/Mistral-7B-Instruct-v0.3"
    token = settings.huggingface_api_token
    if not token:
        return {"raw": user, "fallback": True}

    url = f"https://api-inference.huggingface.co/models/{model}"
    headers = {"Authorization": f"Bearer {token}"}
    payload = {
        "inputs": f"<s>[INST] {system}\n\n{user} [/INST]",
        "parameters": {"max_new_tokens": max_tokens, "temperature": 0.3, "return_full_text": False},
    }
    base = 1.0
    last_err: Exception | None = None
    for attempt in range(3):
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                r = await client.post(url, headers=headers, json=payload)
                if r.status_code == 503:
                    await __import__("asyncio").sleep(base * (2**attempt) + random.uniform(0, 0.5))
                    continue
                r.raise_for_status()
                data = r.json()
                if isinstance(data, list) and data and "generated_text" in data[0]:
                    text = data[0]["generated_text"]
                elif isinstance(data, dict) and "generated_text" in data:
                    text = data["generated_text"]
                else:
                    text = json.dumps(data)
                m = re.search(r"\{[\s\S]*\}", text)
                if m:
                    return json.loads(m.group(0))
                return {"text": text}
        except Exception as e:
            last_err = e
            await __import__("asyncio").sleep(base * (2**attempt) + random.uniform(0, 0.5))
    raise LLMUnavailableError(str(last_err) if last_err else "LLM error")
