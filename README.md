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

规则**只作用于正文和标题**。旧版主程序会把作者、时间、原文 URL 等拼进正文；新版由 pusher 添加这些信息，规则不会读取或修改 `author`、`ts`、`urls`、`extra` 等其他元数据。

`find` 使用 Python `re` 正则，按原文写，无需考虑 Markdown 转义。链接显示文字参与匹配，链接目标和图片（含说明）不参与。正文中的裸网址属于普通文本。

1. **先判断是否丢弃。** `terminate` 在标题和正文纯文本上搜索，两者以换行分隔。正文合并软换行，保留硬换行、段落分隔和代码文字。匹配可以跨越加粗、行内代码、链接等格式边界，例如 `创作**征集**活动` 也能命中 `创作征集活动`。命中后立即丢弃整条消息，返回例如 `{"result":"drop","reason":"命中规则：创作征集活动"}`。
2. **未丢弃才实际替换。** `replace` 分别处理纯文本标题和正文的各个文字节点，**不会跨越格式边界**，也不会改写行内代码或代码块。例如用 `创作征集活动` 替换时不会改动 `创作**征集**活动`。`process.replace` 支持 `re.sub` 分组引用，SDK 把结果作为纯文本转义写回。正则语法和 JSON 字符串本身的转义仍然需要。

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
