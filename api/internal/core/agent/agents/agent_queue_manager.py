#!/usr/bin/env python
# -*- coding: utf-8 -*-
import logging
import os
import queue
import time
import uuid
from queue import Queue
from threading import RLock
from typing import Generator
from uuid import UUID

from redis import Redis

from internal.core.agent.entities.queue_entity import AgentThought, QueueEvent
from internal.entity.conversation_entity import InvokeFrom


class AgentQueueManager:
    """智能体队列管理器"""
    user_id: UUID
    invoke_from: InvokeFrom
    redis_client: Redis
    _queues: dict[str, Queue]

    def __init__(
            self,
            user_id: UUID,
            invoke_from: InvokeFrom,
    ) -> None:
        """构造函数，初始化智能体队列管理器"""
        # 1.初始化数据
        self.user_id = user_id
        self.invoke_from = invoke_from
        self._queues = {}
        self._queue_lock = RLock()
        self._closed_tasks = set()

        # 2.内部初始化redis_client
        from app.http.module import injector
        self.redis_client = injector.get(Redis)

    def listen(self, task_id: UUID) -> Generator:
        """Drain a task queue, then release it even when the client disconnects."""
        timeout = float(os.getenv("AGENT_LISTEN_TIMEOUT", "600"))
        start = time.monotonic()
        last_ping = start
        terminating = False
        task_queue = self.queue(task_id)
        try:
            while True:
                now = time.monotonic()
                if not terminating and now - start >= timeout:
                    terminating = True
                    self.publish(task_id, AgentThought(id=uuid.uuid4(), task_id=task_id, event=QueueEvent.TIMEOUT))
                elif not terminating and self._is_stopped(task_id):
                    terminating = True
                    self.publish(task_id, AgentThought(id=uuid.uuid4(), task_id=task_id, event=QueueEvent.STOP))
                elif not terminating and now - last_ping >= 10:
                    self.publish(task_id, AgentThought(id=uuid.uuid4(), task_id=task_id, event=QueueEvent.PING))
                    last_ping = now
                try:
                    item = task_queue.get(timeout=1)
                except queue.Empty:
                    continue
                if item is None:
                    break
                yield item
        finally:
            with self._queue_lock:
                self._closed_tasks.add(str(task_id))
                self._queues.pop(str(task_id), None)
            try:
                self.redis_client.delete(self.generate_task_belong_cache_key(task_id))
            except Exception:
                logging.warning("清理任务缓存失败，将等待 TTL 过期", exc_info=True)

    def stop_listen(self, task_id: UUID) -> None:
        with self._queue_lock:
            if str(task_id) not in self._closed_tasks:
                self.queue(task_id).put(None)

    def publish(self, task_id: UUID, agent_thought: AgentThought) -> None:
        with self._queue_lock:
            if str(task_id) in self._closed_tasks:
                return
            self.queue(task_id).put(agent_thought)
            if agent_thought.event in [QueueEvent.STOP, QueueEvent.ERROR, QueueEvent.TIMEOUT, QueueEvent.AGENT_END]:
                self.stop_listen(task_id)

    def publish_error(self, task_id: UUID, error) -> None:
        """发布错误信息到队列"""
        self.publish(task_id, AgentThought(
            id=uuid.uuid4(),
            task_id=task_id,
            event=QueueEvent.ERROR,
            observation=str(error),
        ))

    def _is_stopped(self, task_id: UUID) -> bool:
        """检测任务是否停止"""
        if str(task_id) in self._closed_tasks:
            return True
        task_stopped_cache_key = self.generate_task_stopped_cache_key(task_id)
        result = self.redis_client.get(task_stopped_cache_key)

        if result is not None:
            return True
        return False

    def queue(self, task_id: UUID) -> Queue:
        """根据传递的task_id获取对应的任务队列信息"""
        with self._queue_lock:
            # 1.从队列字典中获取对应的任务队列
            q = self._queues.get(str(task_id))

            # 2.检测队列是否存在，如果不存在则创建队列，并添加缓存键标识
            if not q:
                # 3.添加缓存键标识
                user_prefix = "account" if self.invoke_from in [
                    InvokeFrom.WEB_APP, InvokeFrom.DEBUGGER, InvokeFrom.ASSISTANT_AGENT,
                ] else "end-user"

                # 4.设置任务对应的缓存键，代表这次任务已经开始了
                self.redis_client.setex(
                    self.generate_task_belong_cache_key(task_id),
                    1800,
                    f"{user_prefix}-{str(self.user_id)}",
                )

                # 5.将任务队列添加到队列字典中
                q = Queue()
                self._queues[str(task_id)] = q

            return q

    @classmethod
    def set_stop_flag(cls, task_id: UUID, invoke_from: InvokeFrom, user_id: UUID) -> None:
        """根据传递的任务id+调用来源停止某次会话"""
        # 1.获取redis_client客户端
        from app.http.module import injector
        redis_client = injector.get(Redis)

        # 2.获取当前任务的缓存键，如果任务没执行，则不需要停止
        result = redis_client.get(cls.generate_task_belong_cache_key(task_id))
        if not result:
            return

        # 3.计算对应缓存键的结果
        user_prefix = "account" if invoke_from in [
            InvokeFrom.WEB_APP, InvokeFrom.DEBUGGER, InvokeFrom.ASSISTANT_AGENT,
        ] else "end-user"
        if result.decode("utf-8") != f"{user_prefix}-{str(user_id)}":
            return

        # 4.生成停止键标识
        stopped_cache_key = cls.generate_task_stopped_cache_key(task_id)
        redis_client.setex(stopped_cache_key, 600, 1)

    @classmethod
    def generate_task_belong_cache_key(cls, task_id: UUID) -> str:
        """生成任务专属的缓存键"""
        return f"generate_task_belong:{str(task_id)}"

    @classmethod
    def generate_task_stopped_cache_key(cls, task_id: UUID) -> str:
        """生成任务已停止的缓存键"""
        return f"generate_task_stopped:{str(task_id)}"
