#!/usr/bin/env python
# -*- coding: utf-8 -*-
from datetime import datetime
from uuid import uuid4
from langchain_core.pydantic_v1 import BaseModel, Field
from langchain_core.tools import BaseTool, StructuredTool

from internal.lib.helper import add_attribute
from internal.lib.model_clients import generate_image_bytes


class Dalle3ArgsSchema(BaseModel):
    query: str = Field(description="输入应该是生成图像的文本提示(prompt)")


@add_attribute("args_schema", Dalle3ArgsSchema)
def dalle3(**kwargs) -> BaseTool:
    """Keep the saved dalle3 tool ID while using the configured GPT Image API."""
    def generate(query: str) -> str:
        from internal.service.cos_service import CosService
        image = generate_image_bytes(query, size=kwargs.get("size", "1024x1024"),
                                     style=kwargs.get("style", "natural"))
        key = f"generated/{datetime.now():%Y/%m/%d}/{uuid4()}.png"
        CosService.get_client().put_object(CosService.get_bucket(), image, key)
        return CosService.get_file_url(key)

    return StructuredTool.from_function(generate, name="dalle3", args_schema=Dalle3ArgsSchema,
                                        description="根据文字描述生成图片，返回可访问的图片 URL。")
