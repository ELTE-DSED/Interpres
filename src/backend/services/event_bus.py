"""
In-memory event bus for pipeline streaming.

Allows BackgroundTasks to publish events that SSE endpoints can subscribe to,
decoupling pipeline execution from HTTP connection lifecycle.
"""

import asyncio
import logging
from collections import defaultdict

_logger = logging.getLogger(__name__)

# Global: job_id -> set of asyncio.Queue subscribers
_subscribers: dict[str, set[asyncio.Queue]] = defaultdict(set)


def publish(job_id: str, event: dict) -> None:
    for queue in _subscribers.get(job_id, set()):
        queue.put_nowait(event)


def subscribe(job_id: str) -> asyncio.Queue:
    queue: asyncio.Queue = asyncio.Queue()
    _subscribers[job_id].add(queue)
    _logger.info(f"SSE subscriber added for job {job_id} (total: {len(_subscribers[job_id])})")
    return queue


def unsubscribe(job_id: str, queue: asyncio.Queue) -> None:
    _subscribers.get(job_id, set()).discard(queue)
    _logger.info(f"SSE subscriber removed for job {job_id}")


def cleanup(job_id: str) -> None:
    _subscribers.pop(job_id, None)
    _logger.info(f"Event bus cleaned up for job {job_id}")
