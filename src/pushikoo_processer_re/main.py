import re
from importlib.metadata import version

from pushikoo_sdk import ActionRequired, Dropped, Message, Processer, create_app
from pushikoo_sdk.context import CallContext
from pushikoo_sdk.markdown import map_text, parser, rewrite, serialize, to_text
from pushikoo_sdk.plugin import EmptyConfig

from .config import InstanceConfig, Replace, Terminate


def _filter_text(message: Message) -> str:
    # to_text includes image alt text and renders both kinds of break as \n.
    # Keep a zero-text placeholder until after parsing: deleting a soft break
    # would merge adjacent Markdown delimiters, e.g. **a**\n**b**.
    env = {}
    tokens = rewrite(parser().parse(message.body, env), None, False)
    changed = False
    for block in tokens:
        for item in block.children or ():
            if item.type == "softbreak":
                item.type = "image"
                item.attrs = {"src": ""}
                changed = True
            elif item.type == "image":
                item.children = []
                changed = True
    body = to_text(serialize(tokens, env) if changed else message.body)
    return "\n".join(part for part in (message.title, body) if part)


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
            text = _filter_text(message)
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
        body = map_text(message.body, transform)
        return message.model_copy(
            update={"title": title, "body": body if body_changed else message.body}
        )


app = create_app(RegexProcesser())
