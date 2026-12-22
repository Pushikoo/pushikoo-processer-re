# pushikoo-processer-re

[Pushikoo](https://github.com/Pushikoo/Pushikoo) processer that replaces text or drops messages with regular expressions.

## Configuration

The plugin has no settings. Each instance has a list of `rules`; an empty list passes every message.

```json
{
  "rules": [
    {"find": "lottery result", "process": {"type": "terminate"}},
    {"find": "\\*live\\* (\\d+:\\d+)", "process": {"type": "replace", "replace": "🔴 \\1"}}
  ]
}
```

| Field | Meaning |
|---|---|
| `find` | Python regular expression. Write it for the visible text, without Markdown escapes |
| `process.type` | `terminate` drops the message, `replace` changes the matched text |
| `process.replace` | Replacement as in `re.sub`, including group references |

An invalid expression or replacement returns `action_required`.

## Matching

Rules run in order. A `terminate` rule sees the text as changed by the `replace` rules before it.

**`terminate`** searches the whole message as a pusher would show it: title, body, author, time as `%H:%M`, details and source links. A match may cross formatting, so `foo bar` also matches `foo **bar**`. Images and Markdown links in the body are ignored.

**`replace`** changes the title, the author's name and plain text in the body. A match cannot cross formatting. Links, images, code, time, details and source links are never changed.

## Deployment

Add the service to the Compose project of the [Pushikoo](https://github.com/Pushikoo/Pushikoo) host:

```yaml
services:
  re:
    image: ghcr.io/pushikoo/pushikoo-processer-re:<version>
    restart: unless-stopped
    environment:
      PUSHIKOO_URL: http://pushikoo:8000
      PUSHIKOO_PLUGIN_URL: http://re:8000
      PUSHIKOO_JOIN_SECRET: ${PUSHIKOO_JOIN_SECRET}
```

`PUSHIKOO_JOIN_SECRET` is the registration secret of the host. The plugin registers itself; do not publish its port. The plugin keeps no state and needs no volume.

## Development

```sh
uv sync --locked
uv run ruff check && uv run ruff format --check
uv run pytest -q
docker build -t pushikoo-processer-re:local .
```

Tests use the SDK's fake host. CI also runs the [conformance checker](https://github.com/Pushikoo/Pushikoo/blob/main/protocol/README.md#conformance-checker) against the image. A `vX.Y.Z` tag publishes the image and creates a GitHub release.
