"""Short-lived transaction snapshots shared only within one request/turn."""

import asyncio
from contextlib import contextmanager
from contextvars import ContextVar
from copy import deepcopy

_reads = ContextVar("transaction_reads", default=None)


@contextmanager
def transaction_read_scope():
    # Always allocate a fresh scope, including for nested/independent requests.
    token = _reads.set({})
    try:
        yield
    finally:
        _reads.reset(token)


async def shared_transaction_read(user_id, loader):
    reads = _reads.get()
    if reads is None:
        return await loader()
    key = str(user_id)
    if key not in reads:
        reads[key] = asyncio.create_task(loader())
    task = reads[key]
    try:
        # Consumers may annotate/filter results without altering the snapshot.
        return deepcopy(await task)
    except BaseException:
        if reads.get(key) is task:
            reads.pop(key, None)
        raise
