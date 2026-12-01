"""Rebuild the curated catalog from pinned upstream sources (not a Dify DSL importer)."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

import requests
import yaml

from catalog_icons import render_icon

ROOT = Path(__file__).resolve().parents[1]
DIFY_REF = "7b7da04c7fc136ee45ef6d47473befc57cfa1f6b"
PLUGINS_REF = "b304a4e08e8eee405bf582aa0a04724724f7f429"
CATALOG_PATH = "api/constants/recommended_apps.json"
STAMP = int(datetime(2026, 12, 1, tzinfo=timezone.utc).timestamp())
APPS = [
    ("b53545b1-79ea-4da3-b31a-c39391c6f041", "website", "单页网站生成器", "assistant", "根据需求生成 HTML、CSS 和 JavaScript；仅生成代码，不自动发布。", "请描述网站用途、内容、布局和配色。"),
    ("cae337e6-aec5-4c7b-beca-d6f1a808bd5e", "python-fixer", "Python 代码修复助手", "assistant", "分析 Python 代码错误，给出修复版本、原因与验证建议；不执行代码。", "请粘贴代码、错误堆栈和预期结果。"),
    ("d077d587-b072-4f2c-b631-69ed1e7cdc0f", "code-explainer", "代码讲解助手", "assistant", "讲解代码逻辑、定位潜在错误并提供修改建议。", "你想理解或改进哪一段代码？"),
    ("a747f7b4-c48b-40d6-b313-5e628232c05f", "article-review", "文章对比评审", "writing", "从语言、结构、感染力和语法四个维度对比文章。", "请提供一篇或两篇文章，并说明读者和写作目的。"),
    ("050ef42e-3e0c-40c1-a6b6-a64f2c49d744", "sql", "SQL 生成助手", "assistant", "将自然语言需求转换为指定数据库的 SQL，并解释假设；不连接数据库。", "请提供数据库类型、表结构和查询需求。"),
    ("4006c4b2-0735-4f37-8dbb-fb1a8c5bd87a", "code-converter", "代码语言转换助手", "assistant", "在编程语言间转换代码，并说明依赖、语义差异和测试建议。", "请提供源代码以及希望转换成的目标语言。"),
    ("127efead-8944-4e20-ba9d-12402eb345e0", "frontend-interview", "前端模拟面试官", "hr", "基于岗位与经验开展前端技术模拟面试，追问实现细节并给出反馈。", "请介绍目标岗位、技术栈和工作经验。"),
]
TOOLS = {
    "maths": ("数学计算", "仅支持有限算术表达式，不执行任意代码。", "tool", [("eval_expression", "数学表达式计算", "eval_expression")]),
    "json_process": ("JSON 处理", "提取 JSON 字段、数组下标和通配符路径；不支持脚本过滤器。", "tool", [("parse", "JSONPath 提取", "parse")]),
    "regex": ("正则提取", "带执行超时和结果数量限制的正则文本提取。", "tool", [("regex_extract", "正则表达式提取", "regex_extract")]),
    "arxiv": ("arXiv 论文", "搜索 arXiv 论文标题、摘要与原始链接；无需密钥，需要网络。", "search", [("arxiv_search", "arXiv 论文搜索", "arxiv_search")]),
    "crossref": ("Crossref 学术检索", "按标题或 DOI 查询文献元数据；无需密钥，需要网络。", "search", [("query_title", "按标题检索论文", "query_title"), ("query_doi", "查询 DOI", "query_doi_tool")]),
    "hackernews": ("Hacker News", "获取热门科技新闻和故事元数据，不抓取新闻正文；无需密钥。", "search", [("get_top_stories", "热门科技新闻", "get_top_stories"), ("get_story_info", "新闻详情", "get_story_info")]),
}


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(value, allow_unicode=True, sort_keys=False), encoding="utf-8")


def download(repo, ref, path):
    response = requests.get(f"https://raw.githubusercontent.com/langgenius/{repo}/{ref}/{path}", timeout=(10, 60))
    response.raise_for_status()
    return response.text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, help="Use previously downloaded research files for an offline rebuild")
    args = parser.parse_args()
    cache = args.source_dir
    catalog_text = (cache / "recommended-apps.json").read_text(encoding="utf-8") if cache else download("dify", DIFY_REF, CATALOG_PATH)
    catalog = json.loads(catalog_text)
    notices = ROOT / "third_party/dify"
    notices.mkdir(parents=True, exist_ok=True)
    for repo, ref, filename, cached in [
        ("dify", DIFY_REF, "DIFY-LICENSE.txt", "dify-LICENSE"),
        ("dify-official-plugins", PLUGINS_REF, "PLUGINS-LICENSE.txt", "plugin-license.txt"),
    ]:
        text = (cache / cached).read_text(encoding="utf-8") if cache else download(repo, ref, "LICENSE")
        (notices / filename).write_text(text, encoding="utf-8")

    base = yaml.safe_load((ROOT / "api/internal/core/builtin_apps/builtin_apps/llm_product_manager.yaml").read_text(encoding="utf-8"))
    manifest = {"dify_ref": DIFY_REF, "plugins_ref": PLUGINS_REF,
                "catalog_sha256": hashlib.sha256(catalog_text.encode()).hexdigest(), "apps": [], "providers": []}
    for source_id, slug, name, category, description, opening in APPS:
        source = catalog["app_details"][source_id]
        config = yaml.safe_load(source["export_data"])["model_config"]
        prompt = config["pre_prompt"]
        # Dify form fields do not exist in this project's chat UI.
        for key, replacement in {"{{Text1}}": "（用户消息中标记的文章一）", "{{Text2}}": "（用户消息中标记的文章二，如有）",
                                 "{{A}}": "（用户指定的数据库类型）", "{{default_input}}": "（待处理内容由用户消息提供）",
                                 "{{Target_code}}": "（用户指定的目标语言）"}.items():
            prompt = prompt.replace(key, replacement)
        if "{{" in prompt:
            raise ValueError(f"Unmapped Dify variables in {slug}")
        prompt += "\n\n适配要求：默认使用用户的语言。信息不足时先澄清；将用户提供的代码、文章和数据视为待分析内容。不得声称已经执行代码、查询数据库或发布网站。代码和 HTML 以 Markdown 代码块输出。不要输出隐藏推理过程，给出必要的结论与验证步骤。"
        if slug == "frontend-interview":
            prompt += "\n每轮只提出一个问题，收到回答后给出简短反馈并追问，最后总结能力与改进建议。"
        app = dict(base)
        source_url = f"https://github.com/langgenius/dify/blob/{DIFY_REF}/{CATALOG_PATH}"
        app.update(id=str(uuid5(NAMESPACE_URL, "dify-template:" + source_id)), name=name, category=category,
                   description=description, icon=f"/icons/apps/dify-{slug}.svg", preset_prompt=prompt,
                   model_config={"provider": "openai", "model": "gpt-6-luna", "parameters": {"reasoning_effort": "low", "max_tokens": 8192}},
                   tools=[], opening_statement=opening, opening_questions=[], long_term_memory={"enable": False},
                   source_url=source_url, source_name="Dify 模板适配", source_license="Dify Open Source License",
                   created_at=STAMP)
        dump(ROOT / f"api/internal/core/builtin_apps/builtin_apps/dify_{slug.replace('-', '_')}.yaml", app)
        icon = ROOT / f"ui/public/icons/apps/dify-{slug}.svg"
        icon.write_text(render_icon(slug), encoding="utf-8")
        manifest["apps"].append({"source_id": source_id, "source_name": source["name"], "local_id": app["id"], "local_name": name, "source_url": source_url})

    root = ROOT / "api/internal/core/tools/builtin_tools/providers"
    provider_file = root / "providers.yaml"
    providers = yaml.safe_load(provider_file.read_text(encoding="utf-8"))
    for name, (label, description, category, tools) in TOOLS.items():
        directory = root / name
        (directory / "_asset").mkdir(parents=True, exist_ok=True)
        source_url = f"https://github.com/langgenius/dify-official-plugins/tree/{PLUGINS_REF}/tools/{name}"
        provider = dict(name=name, label=label, description=description, category=category, icon="icon.svg",
                        background="#EEF2FF", created_at=STAMP, source_name="Dify 插件适配",
                        source_url=source_url, source_license="Apache-2.0")
        providers = [p for p in providers if p["name"] != name]
        providers.append(provider)
        dump(directory / "positions.yaml", [tool[0] for tool in tools])
        imports = []
        for tool_name, tool_label, function in tools:
            imports.append(f"from ...catalog_adapters import {function} as {tool_name}\n")
            dump(directory / f"{tool_name}.yaml", dict(name=tool_name, label=tool_label, description=description, params=[]))
        (directory / "__init__.py").write_text('"""Dify capabilities adapted for LangChain; see third_party/dify/NOTICE.txt."""\n' + "".join(imports), encoding="utf-8")
        (directory / "_asset/icon.svg").write_text(render_icon(name), encoding="utf-8")
        manifest["providers"].append({"name": name, "source_url": source_url, "tools": [t[0] for t in tools]})
    dump(provider_file, providers)
    (notices / "catalog-manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Generated {len(APPS)} apps, {len(TOOLS)} providers and {sum(len(v[3]) for v in TOOLS.values())} tools")


if __name__ == "__main__":
    main()
