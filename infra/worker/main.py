"""RQ worker entrypoint (Step 5).

Run:  python -m infra.worker.main
Listens on the "perspecta" queue. Each job is one persona of one audit;
scale out by running more worker processes/containers on the same queue
(autoscaling by queue depth is Step 7, demoed in Step 8).
"""

import logging
import os

import redis
from rq import Queue, Worker


def main() -> None:
    logging.basicConfig(
        level=os.environ.get("LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    redis_url = os.environ.get("REDIS_URL", "redis://redis:6379/0")
    connection = redis.Redis.from_url(redis_url)
    queue = Queue("perspecta", connection=connection)
    Worker([queue], connection=connection).work(with_scheduler=False)


if __name__ == "__main__":
    main()
