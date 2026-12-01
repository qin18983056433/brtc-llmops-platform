#!/usr/bin/env python
# -*- coding: utf-8 -*-
from dataclasses import dataclass
from threading import Lock

import tiktoken
from injector import inject, singleton
from langchain.embeddings import CacheBackedEmbeddings
from langchain_community.storage import RedisStore
from langchain_core.embeddings import Embeddings
from langchain_openai import OpenAIEmbeddings
from redis import Redis


@inject
@singleton
@dataclass
class EmbeddingsService:
    """文本嵌入模型服务"""
    _store: RedisStore
    _embeddings: Embeddings
    _cache_backed_embeddings: CacheBackedEmbeddings

    def __init__(self, redis: Redis):
        """构造函数，初始化文本嵌入模型客户端、存储器、缓存客户端"""
        self._store = RedisStore(client=redis)
        self._embeddings = None
        self._cache_backed_embeddings = None
        self._initialization_lock = Lock()

    def _initialize_embeddings(self):
        # One client pair per process; concurrent first requests cannot create duplicates.
        with self._initialization_lock:
            if self._cache_backed_embeddings is not None:
                return
            embeddings = OpenAIEmbeddings(model="text-embedding-3-small")
            cached = CacheBackedEmbeddings.from_bytes_store(
                embeddings, self._store, namespace="embeddings",
            )
            self._embeddings = embeddings
            self._cache_backed_embeddings = cached

    @classmethod
    def calculate_token_count(cls, query: str) -> int:
        """计算传入文本的token数"""
        encoding = tiktoken.encoding_for_model("gpt-3.5")
        return len(encoding.encode(query))

    @property
    def store(self) -> RedisStore:
        return self._store

    @property
    def embeddings(self) -> Embeddings:
        self._initialize_embeddings()
        return self._embeddings

    @property
    def cache_backed_embeddings(self) -> CacheBackedEmbeddings:
        self._initialize_embeddings()
        return self._cache_backed_embeddings
