import re
from importlib.metadata import version
from zoneinfo import ZoneInfo

from pushikoo_sdk import ActionRequired, Dropped, Message, Processer, create_app
from pushikoo_sdk.context import CallContext
from pushikoo_sdk.markdown import parser, rewrite, serialize
from pushikoo_sdk.plugin import EmptyConfig

from .config import InstanceConfig, Replace, Terminate


def _body_text(source: str) -> str:
    """Return filter text without link or image contents.

    Soft line wraps are joined, while explicit breaks and block boundaries are
    retained. This is the same plain-text view used by the ordered drop pass,
    except that legacy StructURL values remain opaque just like images.
    """
    output = []

    def newline() -> None:
        if output and not output[-1].endswith("\n"):
            output.append("\n")

    for block in rewrite(parser().parse(source), None, False):
        if block.type == "inline":
            link_depth = 0
            for item in block.children or ():
                if item.type == "link_open":
                    link_depth += 1
                elif item.type == "link_close":
                    link_depth -= 1
                elif link_depth or item.type == "image":
                    continue
                elif item.type in ("text", "code_inline"):
                    output.append(item.content)
                elif item.type == "hardbreak":
                    output.append("\n")
                elif item.type == "html_inline":
                    output.append("[x]" if "checked=" in item.content else "[ ]")
        elif block.type in ("fence", "code_block"):
            output.append(block.content)
        elif block.type in ("paragraph_close", "heading_close", "tr_close", "hr"):
            newline()
        elif block.type in ("th_close", "td_close"):
            output.append("\t")
    return "".join(output).rstrip("\n")


def _footer_text(
    ctx: CallContext[EmptyConfig, InstanceConfig], message: Message
) -> str:
    timezone = getattr(ctx, "timezone", None)
    zone = ZoneInfo(timezone) if isinstance(timezone, str) else timezone
    if zone is None:
        zone = message.ts.tzinfo
    author = message.author.name if message.author else None
    details = getattr(message, "details", ())
    metadata = [author, message.ts.astimezone(zone).strftime("%H:%M"), *details]
    lines = [" · ".join(value for value in metadata if value)]
    lines.extend(url for url in message.urls if url)
    return "\n".join(lines)


def _filter_text(
    ctx: CallContext[EmptyConfig, InstanceConfig], message: Message
) -> str:
    return "\n".join(
        part
        for part in (
            message.title,
            _body_text(message.body),
            _footer_text(ctx, message),
        )
        if part
    )


def _map_text(source: str, transform) -> str:
    """Transform decoded text while leaving links, images and code untouched."""
    env = {}
    tokens = rewrite(parser().parse(source, env), None, False)
    for block in tokens:
        if block.type != "inline":
            continue
        link_depth = 0
        for item in block.children or ():
            if item.type == "link_open":
                link_depth += 1
            elif item.type == "link_close":
                link_depth -= 1
            elif not link_depth and item.type == "text" and item.content:
                replacement = transform(item.content)
                if replacement != item.content:
                    item.content = replacement
                    item.meta["literal"] = True
    return serialize(tokens, env)


def _replace(index: int, pattern: re.Pattern[str], action: Replace, text: str) -> str:
    if not pattern.search(text):
        return text
    try:
        return pattern.sub(action.replace, text)
    except (re.error, IndexError) as exc:
        raise ActionRequired(f"第 {index} 条规则的替换文本无效：{exc}") from exc


class RegexProcesser(Processer):
    name = "pushikoo-processer-re"
    version = version(name)
    instance_config_model = InstanceConfig

    def process(
        self, ctx: CallContext[EmptyConfig, InstanceConfig], message: Message
    ) -> Message | Dropped:
        rules = []
        last_terminate = 0
        for index, rule in enumerate(ctx.instance_config.rules, 1):
            try:
                rules.append((index, re.compile(rule.find), rule.process))
            except (re.error, OverflowError, RecursionError) as exc:
                raise ActionRequired(
                    f"第 {index} 条规则的正则表达式无效：{exc}"
                ) from exc
            if isinstance(rule.process, Terminate):
                last_terminate = index

        # Simulate preceding replacements in order, without changing the message.
        if last_terminate:
            text = _filter_text(ctx, message)
            for index, pattern, action in rules[:last_terminate]:
                if isinstance(action, Replace):
                    text = _replace(index, pattern, action, text)
                elif pattern.search(text):
                    return Dropped(reason=f"命中规则：{pattern.pattern}")

        replacements = [rule for rule in rules if isinstance(rule[2], Replace)]
        if not replacements:
            return message

        def apply(text: str) -> str:
            for index, pattern, action in replacements:
                text = _replace(index, pattern, action, text)
            return text

        # Do not reformat the Markdown when no body text changed.
        body_changed = False

        def transform(text: str) -> str:
            nonlocal body_changed
            result = apply(text)
            body_changed |= result != text
            return result

        title = apply(message.title) if message.title is not None else None
        author = message.author
        if author is not None and author.name is not None:
            author = author.model_copy(update={"name": apply(author.name)})
        body = _map_text(message.body, transform)
        return message.model_copy(
            update={
                "title": title,
                "author": author,
                "body": body if body_changed else message.body,
            }
        )


app = create_app(RegexProcesser())
