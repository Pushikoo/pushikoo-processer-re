# pushikoo-processer-re

Pushikoo HTTP 协议 1 的正则处理插件。在流程的 getter 和 pusher 之间添加实例，替换文字或丢弃整条消息。

## 部署

将以下服务加入主程序的 Compose 内网。`PUSHIKOO_JOIN_SECRET` 与主程序共用，`PUSHIKOO_PLUGIN_URL` 使用主程序能访问的服务地址。插件无持久状态，不需要数据卷，也不用映射宿主机端口。

```yaml
services:
  re:
    image: ghcr.io/pushikoo/pushikoo-processer-re:rewrite
    restart: unless-stopped
    environment:
      PUSHIKOO_URL: http://pushikoo:8000
      PUSHIKOO_PLUGIN_URL: http://re:8000
      PUSHIKOO_JOIN_SECRET: ${PUSHIKOO_JOIN_SECRET}
```

运行 `docker compose up -d re`，等待自动注册后在主程序里配置实例。`rewrite` 为滚动标签；也可用 `sha-<提交哈希前七位>` 固定构建。

## 配置与迁移

插件级配置为 `{}`。实例配置沿用旧格式，`rules` 缺省或为空数组时原样放行。已有 `common` 实例不需要改字段：

```json
{
  "rules": [
    {"find": "对本次抽奖进行监督，结果公正有效", "process": {"type": "terminate"}},
    {"find": "创作征集活动", "process": {"type": "terminate"}}
  ]
}
```

规则的终止判断尽量复现旧版 Template.v1 的完整文字视图：标题、正文，以及尾部的“作者 · `%H:%M` 时间 · details 各项”，随后逐行追加原文 URL。时间优先使用调用 context 的时区；当前 SDK 0.1.5 尚未暴露该字段时，回退到消息时间自带的时区。当前 SDK 也尚无 `Message.details`，暂按空列表处理，等 SDK 0.3.0 后接上。

`find` 使用 Python `re` 正则，按解码后的原文写，无需考虑 Markdown 转义。正文中的 Markdown 链接（包括显示文字和目标）、图片（包括说明）不参与正文匹配；`message.urls` 则会按旧模板作为尾部普通文字参与终止判断。正文中的普通文字 URL 也仍属于文字。

1. **先判断是否丢弃。** `terminate` 在上述完整文字视图上搜索。正文合并软换行，保留硬换行和块边界；匹配可以跨越加粗等文字格式边界，例如 `创作**征集**活动` 也能命中 `创作征集活动`。规则可以只命中旧模板尾部的作者、时间或 URL。命中后立即丢弃整条消息，返回例如 `{"result":"drop","reason":"命中规则：创作征集活动"}`。
2. **未丢弃才实际替换。** `replace` 只写回标题、作者名和正文的普通文字节点，不跨越格式边界，也不改写链接、图片、行内代码或代码块。时间、URL 和未来的 `details` 都是结构化字段，保持不变；这是与旧版可直接替换整个尾部 `StructText` 的明确差别。`process.replace` 支持 `re.sub` 分组引用，SDK 把正文替换结果作为纯文字转义写回。正则语法和 JSON 字符串本身的转义仍然需要。

**规则顺序仍然有效。** 判断是否丢弃时，按 `rules` 顺序在纯文本副本上模拟前面的替换，再检查后面的 `terminate`。模拟可以跨格式边界，但不写回消息。例如先把「征集」替换为「展示」，再检查「创作征集活动」，原文「创作征集活动」就不会被丢弃；反过来则会直接丢弃。

例如，下面的规则把原文 `*直播* 20:00` 改为 `🔴 20:00`，星号是文字而不是强调标记：

```json
{
  "rules": [
    {"find": "\\*直播\\* (\\d+:\\d+)", "process": {"type": "replace", "replace": "🔴 \\1"}}
  ]
}
```

## 开发与验收

```sh
uv sync --python 3.12 --locked
uv run --locked pytest -q
uv run --locked ruff check
uv run --locked ruff format --check
docker build -t pushikoo-processer-re:local .
```

推送 `rewrite` 后，CI 调用 [SDK 镜像工作流](https://github.com/Pushikoo/pushikoo-sdk-python/blob/v0.1.1/.github/workflows/plugin-image.yml)，通过[协议一致性检查](https://github.com/Pushikoo/Pushikoo/tree/rewrite/protocol)后发布到 GHCR。
