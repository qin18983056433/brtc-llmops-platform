"""Refresh the public text/chat catalog from official documentation (no API keys)."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
import re

import requests
import yaml
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
PROVIDERS = ROOT / "api/internal/core/language_model/providers"
CHECKED = date.today().isoformat()


def fetch(url):
    response = requests.get(url, timeout=30)
    response.raise_for_status()
    response.encoding = "utf-8"
    return response.text


def section(text, heading):
    match = re.search(r"^## " + re.escape(heading) + r"\s*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    return match.group(1) if match else ""


def entry(model, source, context=0, output=0, vision=False, tools=False,
          attributes=None, pricing=None, status="active", label=None):
    return {
        "model": model, "label": label or model, "model_type": "chat",
        "features": ["agent_thought"] + (["tool_call"] if tools else []) + (["image_input"] if vision else []),
        "context_window": context, "max_output_tokens": output,
        "attributes": {"model": model, **(attributes or {})},
        "parameters": [{"name": "max_tokens", "use_template": "max_tokens", "default": min(output or 8192, 8192),
                        "max": output or None}],
        "metadata": {"catalog_status": status, "verified_on": CHECKED, "source": source,
                     "limits_verified": bool(context and output), "pricing_verified": pricing is not None,
                     **({"pricing": pricing} if pricing else {})},
    }


def openai():
    base = "https://developers.openai.com"
    index = fetch(base + "/api/docs/models/all.md")
    links = re.findall(r"\[([^\]]+)\]\((/api/docs/models/[^)]+\.md)\)", index)
    excluded = ("image", "audio", "realtime", "transcribe", "tts", "whisper", "live", "oss", "search", "computer-use", "cyber", "daybreak")
    links = [(label, path) for label, path in links
             if path.rsplit("/", 1)[-1].startswith(("gpt-", "chatgpt-", "o1", "o3", "o4"))
             and not any(x in path.rsplit("/", 1)[-1] for x in excluded)]

    def read_model(link):
        label, path = link
        text = fetch(base + path)
        model = path.rsplit("/", 1)[-1][:-3]
        features = section(text, "Supported features")
        if "Status: Shut down" in text:
            return []
        context = re.search(r"([\d,]+) context window", text)
        output = re.search(r"([\d,]+) max output tokens", text)
        if not context or not output:
            raise ValueError(f"Official limits missing: {model}")
        supports_responses = bool(re.search(r"\| Responses \|[^\n]+\| Supported \|", text))
        if model.startswith(("gpt-5", "gpt-6")) and "chat-latest" not in model and not supports_responses:
            raise ValueError(f"Responses capability needs review: {model}")
        attributes = {"use_responses_api": supports_responses and "chat-latest" not in model}
        if "Reasoning token support" in text:
            attributes["reasoning_effort"] = "low" if not model.endswith("-pro") else "high"
        prices = {}
        for name in ("Input", "Output"):
            match = re.search(r"\| " + name + r" \| \$([\d.]+) \| 1M tokens \|", text)
            if match:
                prices[name.lower()] = float(match.group(1))
        pricing = {**prices, "unit": 0.000001, "currency": "USD"} if len(prices) == 2 else None
        snapshots = [model]
        for line in section(text, "Snapshots").splitlines():
            match = re.match(r"- `([^`]+)`", line)
            if match and "Shut down" not in line and "Deprecated" not in line:
                snapshots.append(match.group(1))
        models = []
        for snapshot in dict.fromkeys(snapshots):
            item = entry(snapshot, base + path.removesuffix(".md"),
                         int(context.group(1).replace(",", "")), int(output.group(1).replace(",", "")),
                         vision="- image_input" in features, tools="- function_calling" in features,
                         attributes=attributes, pricing=pricing,
                         label=label if snapshot == model else snapshot)
            item["metadata"]["streaming"] = "- streaming" in features
            item["metadata"]["deprecated"] = "Status: Deprecated" in text
            if "chat-latest" in snapshot:
                item["parameters"] = []
            if attributes.get("reasoning_effort"):
                options = ["low", "medium", "high"]
                supported = re.search(r"`reasoning\.effort` supports (.*?)(?=\n\n)", text, re.S)
                if supported:
                    documented = re.findall(r"`(none|low|medium|high|xhigh|max)`", supported.group(1))
                    if documented:
                        options = list(dict.fromkeys(documented))
                item["parameters"].append({"name": "reasoning_effort", "label": "推理强度", "type": "string",
                                           "default": attributes["reasoning_effort"],
                                           "options": [{"label": x, "value": x} for x in options]})
                # Reasoning is a selectable parameter, not a duplicate constructor attribute.
                item["attributes"].pop("reasoning_effort")
            models.append(item)
        return models

    with ThreadPoolExecutor(max_workers=6) as executor:
        groups = list(executor.map(read_model, links))
    return list({item["model"]: item for group in groups for item in group}.values())


def moonshot():
    source = "https://platform.kimi.com/docs/models"
    text = fetch(source + ".md")
    models = []
    for line in text.splitlines():
        match = re.match(r"\| `(kimi-[^`]+)` \|", line)
        if not match or "已下线" in line:
            continue
        name = match.group(1)
        legacy = name.startswith("kimi-k2")
        item = entry(name, source, context=262144 if legacy else 1048576, vision=True, tools=True,
                     label=name + ("（仅老账号，计划2026-12下线）" if legacy else ""))
        item["metadata"]["availability"] = "existing_accounts_only" if legacy else "public"
        # The public table does not expose a verified max output; retain 0/unknown.
        models.append(item)
    return models


def deepseek():
    source = "https://api-docs.deepseek.com/quick_start/pricing/"
    text = BeautifulSoup(fetch(source), "html.parser").get_text(" ", strip=True)
    for name in ("deepseek-flash", "deepseek-v4-pro"):
        if name not in text:
            raise ValueError("DeepSeek model names changed; review official pricing table")
    return [entry("deepseek-flash", source, 1000000, 384000, vision=True, tools=True,
                  attributes={"extra_body": {"thinking": {"type": "disabled"}}},
                  pricing={"input": 0.3, "output": 1.2, "unit": 0.000001, "currency": "USD"}),
            entry("deepseek-v4-pro", source, 1000000, 384000, tools=True,
                  attributes={"extra_body": {"thinking": {"type": "disabled"}}},
                  pricing={"input": 1.32, "output": 3.96, "unit": 0.000001, "currency": "USD"})]


def tongyi():
    source = "https://help.aliyun.com/zh/model-studio/text-generation-model"
    soup = BeautifulSoup(fetch(source), "html.parser")
    # Only literal model IDs from the official guide; exclude task-specific APIs.
    names = []
    for code in soup.find_all("code"):
        name = code.get_text(strip=True)
        if re.fullmatch(r"qwen[\w.-]+", name) and not any(x in name for x in ("-mt-", "-long", "character")):
            names.append(name)
    priority = ["qwen4-max", "qwen3.8-max", "qwen3.8-flash", "qwen3.7-plus"]
    names = list(dict.fromkeys([x for x in priority if x in names] + names))
    if not names:
        raise ValueError("No Qwen IDs found; official guide structure changed")
    result = []
    for name in names:
        current = name in {"qwen4-max", "qwen3.8-flash", "qwen3.7-plus"}
        item = entry(name, source, 1000000 if current else 0,
                     131072 if current else 0, vision=current,
                     tools=current or "coder" in name,
                     attributes={"extra_body": {"enable_thinking": False}} if name.startswith(("qwen3", "qwen4")) else {})
        result.append(item)
    return result


def ollama():
    source = "https://ollama.com/library"
    # Installed tags are machine-specific; this is the official library catalog,
    # not a claim that every model is installed or fits this machine.
    soup = BeautifulSoup(fetch(source), "html.parser")
    result = []
    seen = set()
    for link in soup.select('a[href^="/library/"]'):
        name = link["href"].split("/library/", 1)[1]
        if "/" in name or "?" in name or name in seen:
            continue
        seen.add(name)
        text = link.get_text(" ", strip=True)
        if "embedding" in text.lower():
            continue
        item = entry(name, source + "/" + name, vision="vision" in text,
                     tools="tools" in text, attributes={})
        # num_predict is Ollama's output limit; max_tokens is not an Ollama field.
        item["parameters"][0]["name"] = "num_predict"
        item["metadata"]["availability"] = "requires_ollama_pull"
        result.append(item)
    if not result:
        raise ValueError("No Ollama cards found; official library structure changed")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=["all", "openai", "moonshot", "deepseek", "tongyi", "ollama"], default="all")
    args = parser.parse_args()
    names = ["openai", "moonshot", "deepseek", "tongyi", "ollama"] if args.provider == "all" else [args.provider]
    # Fetch and validate the whole requested refresh before replacing any catalog.
    catalogs = {}
    for name in names:
        models = globals()[name]()
        ids = [item["model"] for item in models]
        if not ids or len(ids) != len(set(ids)):
            raise ValueError(f"Empty or duplicate catalog: {name}")
        catalogs[name] = {"verified_on": CHECKED, "scope": "public text/chat models; account availability varies", "models": models}
        print(f"{name}: {len(models)} official model IDs")
    for name, catalog in catalogs.items():
        (PROVIDERS / name / "catalog.yaml").write_text(
            yaml.safe_dump(catalog, allow_unicode=True, sort_keys=False), encoding="utf-8")


if __name__ == "__main__":
    main()
