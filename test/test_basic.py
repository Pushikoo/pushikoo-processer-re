import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from jsonschema import Draft202012Validator
from pushikoo_sdk import Message
from pushikoo_sdk.markdown import Image, escape, parser, split_images, to_text
from pushikoo_sdk.testing import plugin_client

from pushikoo_processer_re import RegexProcesser
from pushikoo_processer_re.main import _footer_text

COMMON = {
    "rules": [
        {"find": "对本次抽奖进行监督，结果公正有效", "process": {"type": "terminate"}},
        {"find": "创作征集活动", "process": {"type": "terminate"}},
    ]
}
MESSAGE = {"source_id": "post", "ts": "2026-12-21T12:00:00Z"}
GOLDEN = json.loads(
    (Path(__file__).parent / "fixtures" / "parity.json").read_text(encoding="utf-8")
)


@pytest.fixture
async def plugin():
    async with plugin_client(RegexProcesser()) as client:
        yield client


async def process(plugin, config, body, *, files=None, timezone="UTC", **metadata):
    response = await plugin.call(
        "/processer/process",
        context={
            "instance_config": config,
            "files": files or {},
            "timezone": timezone,
        },
        message={**MESSAGE, "body": body, **metadata},
    )
    response.raise_for_status()
    return response.json()


def replace(find, replacement):
    return {"find": find, "process": {"type": "replace", "replace": replacement}}


def struct_markdown(struct):
    parts = []
    for item in struct["content"]:
        if item["type"] in ("text", "title"):
            text = escape(item["text"])
            if item.get("bold"):
                text = f"**{text}**"
            if item.get("italic"):
                text = f"*{text}*"
            parts.append(text)
        elif item["type"] == "image":
            parts.append(f"![{escape(item.get('alt', ''))}]({item['source']})")
        elif item["type"] == "url":
            title = struct_markdown({"content": [item["title"]]})
            parts.append(f"[{title}]({item['source']})")
        else:
            raise AssertionError(f"unknown legacy Struct element: {item['type']}")
    return "".join(parts)


def image_sources(markdown):
    return [part.src for part in split_images(markdown) if isinstance(part, Image)]


@pytest.mark.parametrize("case", GOLDEN, ids=lambda case: case["message_identifier"])
async def test_real_message_and_flowitem_parity(plugin, case):
    before = struct_markdown(case["message_content"])
    expected = struct_markdown(case["flowitem_content"])
    result = await process(plugin, COMMON, before)

    if case["old_status"] == "dropped":
        assert result == {"result": "drop", "reason": "命中规则：创作征集活动"}
    else:
        assert result["result"] == "message"
        assert result["message"]["body"] == expected
        assert image_sources(result["message"]["body"]) == image_sources(expected)


async def test_common_config_validates_against_registered_manifest(plugin):
    manifest = plugin.host.registrations[0].manifest
    assert manifest.name == "pushikoo-processer-re"
    assert manifest.role == "processer"
    Draft202012Validator(manifest.config_schema).validate({})
    Draft202012Validator(manifest.instance_config_schema).validate(COMMON)


@pytest.mark.parametrize("phrase", ["对本次抽奖进行监督，结果公正有效", "创作征集活动"])
async def test_common_terminate(plugin, phrase):
    result = await process(plugin, COMMON, f"公告：**本期{phrase}。**")
    assert result == {"result": "drop", "reason": f"命中规则：{phrase}"}


@pytest.mark.parametrize(
    "body",
    [
        "**对本次抽奖**进行监督，结果公正有效",
        "对本次`抽奖`进行监督，结果公正有效",
    ],
)
async def test_common_terminate_across_markdown_boundaries(plugin, body):
    result = await process(plugin, COMMON, body)
    assert result == {
        "result": "drop",
        "reason": "命中规则：对本次抽奖进行监督，结果公正有效",
    }


@pytest.mark.parametrize(
    ("body", "text"),
    [
        ("一行\n二行", "一行 二行"),
        ("一行\\\n二行", "一行\n二行"),
        ("一段\n\n二段", "一段\n二段"),
    ],
)
async def test_filter_text_follows_markdown_line_breaks(plugin, body, text):
    rules = [{"find": f"^{text}\n12:00$", "process": {"type": "terminate"}}]
    result = await process(plugin, {"rules": rules}, body)
    assert result["result"] == "drop"


async def test_newline_in_replacement_is_a_hard_break(plugin):
    result = await process(plugin, {"rules": [replace("，", "\n")]}, "甲，乙")
    assert result["message"]["body"] == "甲\\\n乙\n"
    assert to_text(result["message"]["body"]) == "甲\n乙"


async def test_terminate_matches_title_body_and_footer_together(plugin):
    rules = [{"find": r"^通知\n创作征集活动\n12:00$", "process": {"type": "terminate"}}]
    result = await process(plugin, {"rules": rules}, "创作**征集**活动", title="通知")
    assert result["result"] == "drop"


async def test_terminate_ignores_links_and_entire_image(plugin):
    key = plugin.host.add_file(b"image", "image/png")
    files = {key: {**plugin.host.info(key), "width": 1, "height": 1}}
    body = (
        "[创作征集活动](https://example.org/post) "
        f"![创作征集活动](pushikoo://files/{key})"
    )
    rules = [
        *COMMON["rules"],
        {"find": "example|pushikoo", "process": {"type": "terminate"}},
    ]
    result = await process(plugin, {"rules": rules}, body, files=files)
    assert result["message"]["body"] == body


@pytest.mark.parametrize(
    "body", ["创作\n\n征集活动", "创作  \n征集活动", "普通公告 <https://example.org>"]
)
async def test_common_passes_unmatched_message_unchanged(plugin, body):
    result = await process(plugin, COMMON, body, author={"name": "发布者"})
    assert result["result"] == "message"
    assert result["message"]["body"] == body
    assert result["message"]["title"] is None


async def test_common_drops_on_plain_title(plugin):
    result = await process(plugin, COMMON, "通知", title="本期创作征集活动")
    assert result == {"result": "drop", "reason": "命中规则：创作征集活动"}


async def test_common_drops_on_plain_author(plugin):
    result = await process(
        plugin, COMMON, "通知", author={"id": "author", "name": "创作征集活动"}
    )
    assert result == {"result": "drop", "reason": "命中规则：创作征集活动"}


@pytest.mark.parametrize(
    ("find", "metadata", "timezone"),
    [
        (
            r"(?m)^20:34$",
            {"ts": "2026-12-21T12:34:00Z"},
            "Asia/Shanghai",
        ),
        (
            r"(?m)^12:00 · 上海$",
            {"details": ["上海"]},
            "UTC",
        ),
        (
            r"https://example\.org/only-in-footer",
            {"urls": ["https://example.org/only-in-footer"]},
            "UTC",
        ),
    ],
)
async def test_terminate_matches_only_template_footer_text(
    plugin, find, metadata, timezone
):
    rules = [{"find": find, "process": {"type": "terminate"}}]
    result = await process(
        plugin, {"rules": rules}, "普通正文", timezone=timezone, **metadata
    )
    assert result == {"result": "drop", "reason": f"命中规则：{find}"}


def test_template_footer_uses_context_timezone():
    message = Message(
        source_id="post",
        ts="2026-12-21T12:34:00Z",
        body="普通正文",
        author={"name": "作者"},
        urls=["https://example.org/post"],
    )
    ctx = SimpleNamespace(timezone="Asia/Shanghai")
    assert _footer_text(ctx, message) == ("作者 · 20:34\nhttps://example.org/post")


async def test_replace_does_not_modify_structured_footer_fields(plugin):
    rules = [replace(r"12:00|example\.org", "changed")]
    result = await process(
        plugin,
        {"rules": rules},
        "普通正文",
        urls=["https://example.org/post"],
    )
    message = result["message"]
    assert message["ts"] == MESSAGE["ts"]
    assert message["urls"] == ["https://example.org/post"]


async def test_decoded_text_and_literal_replacement(plugin):
    rules = [replace(r"\*活动\* & (\d+)", r"[\1](https://example.org) **文字**")]
    result = await process(
        plugin, {"rules": rules}, escape("*活动* & 42"), title="*活动* & 42"
    )
    message = result["message"]
    expected = "[42](https://example.org) **文字**"
    assert message["title"] == expected
    assert parser().render(message["body"]).strip() == f"<p>{expected}</p>"


async def test_ordered_replacements_and_metadata(plugin):
    rules = [replace(r"\bcat\b", "dog"), replace(r"(?<=d)o(?=g)", "i")]
    metadata = {
        **MESSAGE,
        "source_id": "cat",
        "author": {"id": "cat", "name": "cat"},
        "urls": ["https://example.org/cat"],
        "extra": {"region": "cat"},
    }
    result = await process(
        plugin, {"rules": rules}, "cat category cat", title="cat", **metadata
    )
    message = result["message"]
    assert to_text(message.pop("body")) == "dig category dig"
    assert message == {
        **metadata,
        "title": "dig",
        "author": {"id": "cat", "name": "dig"},
        "details": [],
    }


async def test_terminate_sees_replacement_and_reports_pattern(plugin):
    rules = [
        replace("foo", "bar"),
        {"find": "ba[rz]", "process": {"type": "terminate"}},
        replace("bar", "foo"),
    ]
    result = await process(plugin, {"rules": rules}, "foo")
    assert result == {"result": "drop", "reason": "命中规则：ba[rz]"}


async def test_prior_replace_can_prevent_terminate(plugin):
    rules = [replace("征集", "展示"), *COMMON["rules"]]
    result = await process(plugin, {"rules": rules}, "创作**征集**活动")
    assert result["message"]["body"].strip() == "创作**展示**活动"


async def test_simulated_replace_can_cross_formatting_but_output_cannot(plugin):
    body = "创作**征集**活动"
    rules = [replace("创作征集活动", "抽奖")]
    passed = await process(plugin, {"rules": rules}, body)
    assert passed["message"]["body"] == body

    rules.append({"find": "抽奖", "process": {"type": "terminate"}})
    dropped = await process(plugin, {"rules": rules}, body)
    assert dropped == {"result": "drop", "reason": "命中规则：抽奖"}


async def test_later_replace_cannot_prevent_terminate(plugin):
    rules = [*COMMON["rules"], replace("征集", "展示")]
    result = await process(plugin, {"rules": rules}, "创作**征集**活动")
    assert result == {"result": "drop", "reason": "命中规则：创作征集活动"}


async def test_links_images_and_code_do_not_change(plugin):
    key = plugin.host.add_file(b"image", "image/png")
    files = {key: {**plugin.host.info(key), "width": 1, "height": 1}}
    image = f"![cat](pushikoo://files/{key})"
    protected = f"{image} `cat`\n\n```text\ncat\n```\n"
    rules = [replace("cat|pushikoo", "dog")]
    result = await process(
        plugin,
        {"rules": rules},
        f"[cat](https://example.org/cat) {protected}",
        files=files,
    )
    assert result["message"]["body"] == f"[cat](https://example.org/cat) {protected}"


async def test_empty_config_is_noop(plugin):
    result = await process(plugin, {}, "hello")
    assert result["message"]["body"] == "hello"


@pytest.mark.parametrize("rule", [replace("[", "x"), replace("x", r"\2")])
async def test_invalid_rule_requires_correction(plugin, rule):
    response = await plugin.call(
        "/processer/process",
        context={"instance_config": {"rules": [rule]}},
        message={**MESSAGE, "body": "x"},
    )
    assert response.status_code == 502
    error = response.json()
    assert error["code"] == "action_required"
    assert error["retryable"] is True
    assert "第 1 条规则" in error["message"]
