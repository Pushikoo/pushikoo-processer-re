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

规则**只作用于正文和标题**。先处理纯文本标题 `title`，再依次处理正文 `body` 的 Markdown 文字节点。旧版主程序会把作者、时间、原文 URL 等拼进正文；新版由 pusher 添加这些信息，规则不会读取或修改 `author`、`ts`、`urls`、`extra` 等其他元数据。

- 每个节点独立按数组顺序执行，后一条规则看到前一条替换后的文本。不能跨节点匹配，例如 `创作**征集**活动` 不会命中连续的 `创作征集活动`。
- `find` 使用 Python `re` 正则，按原文写，不匹配 Markdown 转义符。链接的显示文字参与匹配；链接目标、图片（含说明）、行内代码和代码块不参与。正文中的裸网址是普通文本。
- `terminate` 搜索命中即丢弃整条消息，不再推送。返回示例：`{"result":"drop","reason":"命中规则：创作征集活动"}`。
- `replace` 用 `process.replace` 替换全部匹配，支持 `re.sub` 分组引用。结果是纯文本，SDK 自动处理 Markdown 转义。正则语法和 JSON 字符串本身的转义仍然需要。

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
