#!/usr/bin/env python
# -*- coding: utf-8 -*-
from dataclasses import dataclass

from injector import inject

from internal.schema.oauth_schema import AuthorizeReq, AuthorizeResp
from internal.service import OAuthService
from pkg.response import success_json, validate_error_json


@inject
@dataclass
class OAuthHandler:
    """第三方授权认证处理器"""
    oauth_service: OAuthService

    def provider(self, provider_name: str):
        """根据传递的提供商名字获取授权认证重定向地址"""
        # 1.根据provider_name获取授权服务提供商
        redirect_url = self.oauth_service.authorization_url(provider_name)

        return success_json({"redirect_url": redirect_url})

    def authorize(self, provider_name: str):
        """根据传递的提供商名字+code获取第三方授权信息"""
        # 1.提取请求数据并校验
        req = AuthorizeReq()
        if not req.validate():
            return validate_error_json(req.errors)

        # 2.调用服务登录账号
        credential = self.oauth_service.oauth_login(provider_name, req.code.data, req.state.data)

        return success_json(AuthorizeResp().dump(credential))
