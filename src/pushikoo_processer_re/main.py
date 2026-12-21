import re
from importlib.metadata import version

from pushikoo_sdk import ActionRequired, Dropped, Message, Processer, create_app
from pushikoo_sdk.context import CallContext
from pushikoo_sdk.markdown import map_text
from pushikoo_sdk.plugin import EmptyConfig

from .config import InstanceConfig, Terminate


class _Drop(Exception):
    """Stop map_text at the first matching terminate rule."""


class RegexProcesser(Processer):
    name = "pushikoo-processer-re"
    version = version(name)
    instance_config_model = InstanceConfig

    def process(
        self, ctx: CallContext[EmptyConfig, InstanceConfig], message: Message
    ) -> Message | Dropped:
        if not ctx.instance_config.rules:
            return message

        rules = []
        for index, rule in enumerate(ctx.instance_config.rules, 1):
            try:
                rules.append((re.compile(rule.find), rule.process))
            except (re.error, OverflowError, RecursionError) as exc:
                raise ActionRequired(
                    f"第 {index} 条规则的正则表达式无效：{exc}"
                ) from exc

        def apply(text: str) -> str:
            for index, (pattern, action) in enumerate(rules, 1):
                if not pattern.search(text):
                    continue
                if isinstance(action, Terminate):
                    raise _Drop(pattern.pattern)
                try:
                    text = pattern.sub(action.replace, text)
                except (re.error, IndexError) as exc:
                    raise ActionRequired(
                        f"第 {index} 条规则的替换文本无效：{exc}"
                    ) from exc
            return text

        # map_text also serializes the Markdown. Keep the original bytes when
        # no body text changed (in particular for filter-only instances).
        body_changed = False

        def transform(text: str) -> str:
            nonlocal body_changed
            result = apply(text)
            body_changed |= result != text
            return result

        try:
            title = apply(message.title) if message.title is not None else None
            body = map_text(message.body, transform)
        except _Drop as match:
            return Dropped(reason=f"命中规则：{match}")
        return message.model_copy(
            update={"title": title, "body": body if body_changed else message.body}
        )


app = create_app(RegexProcesser())
