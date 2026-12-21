import pytest
from jsonschema import Draft202012Validator
from pushikoo_sdk.markdown import escape, to_html, to_text
from pushikoo_sdk.testing import plugin_client

from pushikoo_processer_re import RegexProcesser

COMMON = {
    "rules": [
        {"find": "对本次抽奖进行监督，结果公正有效", "process": {"type": "terminate"}},
        {"find": "创作征集活动", "process": {"type": "terminate"}},
    ]
}
MESSAGE = {"source_id": "post", "ts": "2026-12-21T12:00:00Z"}


@pytest.fixture
async def plugin():
    async with plugin_client(RegexProcesser()) as client:
        yield client


async def process(plugin, config, body, *, files=None, **metadata):
    response = await plugin.call(
        "/processer/process",
        context={"instance_config": config, "files": files or {}},
        message={**MESSAGE, "body": body, **metadata},
    )
    response.raise_for_status()
    return response.json()


def replace(find, replacement):
    return {"find": find, "process": {"type": "replace", "replace": replacement}}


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


async def test_common_passes_unmatched_message_unchanged(plugin):
    body = "创作**征集**活动 <https://example.org> `创作征集活动`"
    result = await process(plugin, COMMON, body, author={"name": "创作征集活动"})
    assert result["result"] == "message"
    assert result["message"]["body"] == body
    assert result["message"]["title"] is None


async def test_common_drops_on_plain_title(plugin):
    result = await process(plugin, COMMON, "通知", title="本期创作征集活动")
    assert result == {"result": "drop", "reason": "命中规则：创作征集活动"}


async def test_decoded_text_and_literal_replacement(plugin):
    rules = [replace(r"\*活动\* & (\d+)", r"[\1](https://example.org) **文字**")]
    result = await process(
        plugin, {"rules": rules}, escape("*活动* & 42"), title="*活动* & 42"
    )
    message = result["message"]
    expected = "[42](https://example.org) **文字**"
    assert message["title"] == expected
    assert to_html(message["body"]).strip() == f"<p>{expected}</p>"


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
    assert message == {**metadata, "title": "dig"}


async def test_terminate_sees_replacement_and_reports_pattern(plugin):
    rules = [
        replace("foo", "bar"),
        {"find": "ba[rz]", "process": {"type": "terminate"}},
        replace("bar", "foo"),
    ]
    result = await process(plugin, {"rules": rules}, "foo")
    assert result == {"result": "drop", "reason": "命中规则：ba[rz]"}


async def test_link_label_changes_but_destinations_images_and_code_do_not(plugin):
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
    assert result["message"]["body"] == f"[dog](https://example.org/cat) {protected}"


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
    assert response.status_code == 400
    error = response.json()
    assert error["code"] == "action_required"
    assert error["retryable"] is False
    assert "第 1 条规则" in error["message"]
