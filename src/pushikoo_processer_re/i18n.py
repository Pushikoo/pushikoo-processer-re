"""Configuration form translations."""

DATA = {
    "instance.rules": {
        "zh": {
            "title": "处理规则",
            "description": "按顺序的正则规则列表；`terminate` 丢弃整条消息，`replace` "
            "只改标题、正文和作者名的文字，留空放行。",
        },
        "en": {
            "title": "Rules",
            "description": "Ordered regex rules: `terminate` drops the whole "
            "message; `replace` changes only plain text in title, "
            "body, and author name. Empty passes through unchanged.",
        },
        "ja": {
            "title": "処理ルール",
            "description": "順番に実行する正規表現ルールの一覧です。`terminate` "
            "に一致するとメッセージ全体を破棄し、`replace` "
            "はタイトル・本文・著者名の通常テキストだけを置換します。空の場合はそのまま通過します。",
        },
    },
    "instance.rules[].find": {
        "zh": {
            "title": "匹配正则",
            "description": "填写匹配内容的 Python 正则表达式；`terminate` "
            "在含作者、时间和原文链接的完整内容中查找，`replace` "
            "只匹配标题、正文和作者名的普通文字。正则无效时会提示修正。",
        },
        "en": {
            "title": "Match pattern",
            "description": "Python regex matched against the source text. "
            "`terminate` searches the full content including "
            "author, time, and source links; `replace` "
            "matches only plain text in title, body, and "
            "author name. Invalid patterns prompt for a fix.",
        },
        "ja": {
            "title": "一致パターン",
            "description": "内容に一致させる Python 正規表現です。`terminate` "
            "は著者・時刻・元リンクを含む全文を検索し、`replace` "
            "はタイトル・本文・著者名の通常テキストだけに一致します。無効な正規表現は修正を促します。",
        },
    },
    "instance.rules[].process": {
        "zh": {
            "title": "命中动作",
            "description": "选择匹配后的动作：`terminate` 丢弃整条消息，`replace` "
            "按「替换文本」改写标题、正文和作者名。",
        },
        "en": {
            "title": "Action",
            "description": "Action on a match: `terminate` drops the "
            "whole message; `replace` rewrites the title, "
            "body, and author name with the replacement "
            "text.",
        },
        "ja": {
            "title": "一致時の動作",
            "description": "一致したときの動作です。`terminate` "
            "はメッセージ全体を破棄し、`replace` "
            "は「置換テキスト」でタイトル・本文・著者名を書き換えます。",
        },
    },
    "instance.rules[].process.type": {
        "zh": {"title": "动作类型", "description": "由所选动作决定，不用修改。"},
        "en": {
            "title": "Action type",
            "description": "Determined by the chosen action; no need to change.",
        },
        "ja": {
            "title": "動作種別",
            "description": "選択した動作によって決まります。変更は不要です。",
        },
    },
    "instance.rules[].process.replace": {
        "zh": {
            "title": "替换文本",
            "description": "仅 `replace` 规则使用；填写替换后的文本，支持 `\\1` "
            "等分组引用，空字符串可删除命中内容。",
        },
        "en": {
            "title": "Replacement",
            "description": "Used only by `replace` rules: "
            "replacement text supporting `\\1` "
            "group references; an empty string "
            "removes the match.",
        },
        "ja": {
            "title": "置換テキスト",
            "description": "`replace` "
            "ルールでのみ使用します。置換後のテキストを入力し、`\\1` "
            "などのグループ参照が使えます。空文字にすると一致部分を削除します。",
        },
    },
    "instance.$defs.Rule": {
        "zh": {
            "title": "规则",
            "description": "单条规则，包含匹配正则和命中后的动作。",
        },
        "en": {
            "title": "Rule",
            "description": "One rule with a match pattern and an action.",
        },
        "ja": {
            "title": "ルール",
            "description": "一致パターンと一致時の動作を持つ 1 件のルールです。",
        },
    },
    "instance.$defs.Replace": {
        "zh": {
            "title": "替换规则",
            "description": "命中后替换标题、正文和作者名中的普通文字，不改链接、图片和代码。",
        },
        "en": {
            "title": "Replace rule",
            "description": "Rewrites plain text in title, body, and author "
            "name without changing links, images, or code.",
        },
        "ja": {
            "title": "置換ルール",
            "description": "一致時にタイトル・本文・著者名の通常テキストを置換します。リンク、画像、コードは変更しません。",
        },
    },
    "instance.$defs.Terminate": {
        "zh": {
            "title": "终止规则",
            "description": "命中后丢弃整条消息，不再执行后续替换。",
        },
        "en": {
            "title": "Terminate rule",
            "description": "Drops the whole message on a match and skips "
            "further replacements.",
        },
        "ja": {
            "title": "終了ルール",
            "description": "一致するとメッセージ全体を破棄し、以降の置換は行いません。",
        },
    },
}


def extra(path: str) -> dict:
    return {"x-i18n": DATA[path]}
