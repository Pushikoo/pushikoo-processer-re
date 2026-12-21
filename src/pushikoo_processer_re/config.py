from typing import Literal

from pydantic import BaseModel, Field


class Terminate(BaseModel):
    type: Literal["terminate"] = "terminate"


class Replace(BaseModel):
    type: Literal["replace"] = "replace"
    replace: str = Field(description="替换文本，支持 Python re.sub 的分组引用")


class Rule(BaseModel):
    find: str = Field(description="匹配原文的 Python 正则表达式")
    process: Terminate | Replace


class InstanceConfig(BaseModel):
    rules: list[Rule] = Field(
        default_factory=list,
        description="按顺序执行：在标题和正文纯文本上判断丢弃，按文字节点写回替换",
    )
