from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .i18n import extra


class Terminate(BaseModel):
    model_config = ConfigDict(json_schema_extra=extra("instance.$defs.Terminate"))
    type: Literal["terminate"] = Field(
        "terminate", json_schema_extra=extra("instance.rules[].process.type")
    )


class Replace(BaseModel):
    model_config = ConfigDict(json_schema_extra=extra("instance.$defs.Replace"))
    type: Literal["replace"] = Field(
        "replace", json_schema_extra=extra("instance.rules[].process.type")
    )
    replace: str = Field(
        description="替换文本，支持 Python re.sub 的分组引用",
        json_schema_extra=extra("instance.rules[].process.replace"),
    )


class Rule(BaseModel):
    model_config = ConfigDict(json_schema_extra=extra("instance.$defs.Rule"))
    find: str = Field(
        description="匹配原文的 Python 正则表达式",
        json_schema_extra=extra("instance.rules[].find"),
    )
    process: Terminate | Replace = Field(
        json_schema_extra=extra("instance.rules[].process")
    )


class InstanceConfig(BaseModel):
    rules: list[Rule] = Field(
        default_factory=list,
        description="按顺序执行：终止判断包含旧模板尾部；替换只写回标题、正文和作者名",
        json_schema_extra=extra("instance.rules"),
    )
