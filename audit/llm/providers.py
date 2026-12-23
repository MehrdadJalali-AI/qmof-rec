"""LLM providers for the QMOF-Audit explanation experiment.

All calls go through ``CachedLLM``: every request and response is stored in a
JSONL cache keyed by a hash of (provider, model, messages, parameters), so a
run can be replayed exactly without calling the API again.

Providers:
    openai  - pinned model via the OpenAI API (QMOF-Rec's own provider); needs OPENAI_API_KEY
    gemini  - via google-genai; needs GEMINI_API_KEY (optional)
    ollama  - open model on a local Ollama server (OLLAMA_BASE_URL, default http://localhost:11434/v1); no key
    fake    - deterministic stand-in for tests and dry runs; makes no network calls
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path
from typing import Protocol

DEFAULT_MODELS = {"openai": "gpt-4o-mini-2024-07-18", "gemini": "gemini-2.0-flash-001",
                  "ollama": "llama3.1:8b-instruct-q4_K_M", "fake": "fake-1"}


class Provider(Protocol):
    name: str
    model: str

    def complete(self, messages: list[dict], *, json_mode: bool = False) -> str: ...


class OpenAIProvider:
    name = "openai"

    def __init__(self, model: str, temperature: float = 0.0, seed: int = 42):
        from openai import OpenAI

        if not os.getenv("OPENAI_API_KEY"):
            raise RuntimeError("OPENAI_API_KEY is not set")
        self.client, self.model, self.temperature, self.seed = OpenAI(), model, temperature, seed

    def complete(self, messages, *, json_mode=False):
        kwargs = {"model": self.model, "messages": messages, "temperature": self.temperature, "seed": self.seed}
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        resp = self.client.chat.completions.create(**kwargs)
        return resp.choices[0].message.content or ""


class OllamaProvider(OpenAIProvider):
    """Local open model through Ollama's OpenAI-compatible endpoint."""

    name = "ollama"

    def __init__(self, model: str, temperature: float = 0.0, seed: int = 42):
        from openai import OpenAI

        self.client = OpenAI(base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1"), api_key="ollama",
                             timeout=1800)
        self.model, self.temperature, self.seed = model, temperature, seed


class GeminiProvider:
    name = "gemini"

    def __init__(self, model: str, temperature: float = 0.0, seed: int = 42):
        from google import genai

        key = os.getenv("GEMINI_API_KEY")
        if not key:
            raise RuntimeError("GEMINI_API_KEY is not set")
        self.client, self.model, self.temperature, self.seed = genai.Client(api_key=key), model, temperature, seed

    def complete(self, messages, *, json_mode=False):
        from google.genai import types

        system = "\n".join(m["content"] for m in messages if m["role"] == "system")
        contents = [types.Content(role="user" if m["role"] == "user" else "model", parts=[types.Part(text=m["content"])])
                    for m in messages if m["role"] != "system"]
        cfg = types.GenerateContentConfig(system_instruction=system or None, temperature=self.temperature,
                                          seed=self.seed,
                                          response_mime_type="application/json" if json_mode else None)
        return self.client.models.generate_content(model=self.model, contents=contents, config=cfg).text or ""


class FakeProvider:
    """Deterministic stand-in. Explanations repeat the facts it is given and add one application claim;
    extraction uses the rule-based extractor sentence by sentence. Good for testing the pipeline only."""

    name, model = "fake", "fake-1"

    def complete(self, messages, *, json_mode=False):
        user = messages[-1]["content"]
        if json_mode:
            import sys
            sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "verifier"))
            from claims import extract

            text = user.split("EXPLANATION:", 1)[-1]
            claims = []
            for sent in re.split(r"(?<=[.!?])\s+", text.strip()):
                f = extract(sent)
                if f.kind != "unparsed":
                    claims.append({"kind": f.kind, "materials": f.materials, "prop": f.prop, "args": f.args,
                                   "run": f.run, "text": sent, "claim_type": f.claim_type})
                elif re.search(r"qmof-[0-9a-f]{7}", sent):
                    claims.append({"kind": "unparsed", "materials": re.findall(r"qmof-[0-9a-f]{7}", sent),
                                   "text": sent})
            return json.dumps({"claims": claims})
        qid = (re.findall(r"qmof-[0-9a-f]{7}", user) or ["the material"])[0]
        out = []
        bg = re.search(r"band_gap: ([\d.]+) eV", user)
        if bg:
            out.append(f"The band gap of {qid} is {bg.group(1)} eV.")
        elif "band_gap: missing" in user:
            out.append(f"{qid} has a calculated band gap of 0 eV.")
        den = re.search(r"density: ([\d.]+) g/cm3", user)
        if den:
            out.append(f"The density of {qid} is {den.group(1)} g/cm3.")
        if "evidence type" not in user:
            out.append(f"{qid} is highly porous.")
        return " ".join(out) or f"{qid} is a good candidate."


class CachedLLM:
    def __init__(self, provider: Provider, cache_path: Path):
        self.provider, self.cache_path = provider, Path(cache_path)
        self.cache: dict[str, str] = {}
        self.hits = self.calls = 0
        if self.cache_path.exists():
            for line in self.cache_path.open(encoding="utf-8"):
                row = json.loads(line)
                self.cache[row["key"]] = row["response"]

    def _key(self, messages, json_mode) -> str:
        p = self.provider
        blob = json.dumps({"provider": p.name, "model": p.model, "messages": messages, "json": json_mode,
                           "temperature": getattr(p, "temperature", 0.0), "seed": getattr(p, "seed", None)},
                          sort_keys=True)
        return hashlib.sha256(blob.encode()).hexdigest()

    def complete(self, messages: list[dict], *, json_mode: bool = False) -> str:
        key = self._key(messages, json_mode)
        if key in self.cache:
            self.hits += 1
            return self.cache[key]
        self.calls += 1
        response = self.provider.complete(messages, json_mode=json_mode)
        self.cache[key] = response
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        with self.cache_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"key": key, "provider": self.provider.name, "model": self.provider.model,
                                 "messages": messages, "json": json_mode, "response": response}) + "\n")
        return response


def make_provider(name: str, model: str | None = None) -> Provider:
    model = model or DEFAULT_MODELS[name]
    if name == "openai":
        return OpenAIProvider(model)
    if name == "ollama":
        return OllamaProvider(model)
    if name == "gemini":
        return GeminiProvider(model)
    if name == "fake":
        return FakeProvider()
    raise ValueError(f"unknown provider {name}")
