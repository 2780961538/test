import asyncio
from typing import List, Callable, Any


class AsyncTaskManager:
    """async task manager with concurrency control"""

    def __init__(self, max_concurrent: int = 10):
        """initialize task manager with max concurrency"""
        self.semaphore = asyncio.Semaphore(max_concurrent)
        self.max_concurrent = max_concurrent

    async def run_tasks(self, tasks: List[Callable], args_list: List[List[Any]]) -> List[Any]:
        """run multiple async tasks with concurrency control"""
        if len(tasks) != len(args_list):
            raise ValueError("tasks and args_list must have the same length")

        bounded_tasks = [self._bounded_task(t, *args) for t, args in zip(tasks, args_list)]
        return await asyncio.gather(*bounded_tasks)

    async def _bounded_task(self, task: Callable, *args) -> Any:
        """wrap task with semaphore to control concurrency"""
        async with self.semaphore:
            return await task(*args)
