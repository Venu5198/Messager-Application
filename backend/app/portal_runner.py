"""Run OncoCircle AI across shared port 8000 and dedicated role ports 8001-8005 in one shared process."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import signal

import uvicorn

from backend.app.config import ROLE_PORT_MAP, get_settings
from backend.app.main import app


async def serve_all_ports() -> None:
    """Initialize lifespan once, then serve shared port 8000 and role ports 8001-8005 concurrently."""
    settings = get_settings()
    logger = logging.getLogger("backend.app.portal_runner")
    ports = [settings.port, *[p for p in sorted(ROLE_PORT_MAP) if p != settings.port]]
    servers: list[uvicorn.Server] = []

    for port in ports:
        cfg = uvicorn.Config(
            app,
            host=settings.host,
            port=port,
            log_level=settings.log_level.lower(),
            lifespan="off",
        )
        srv = uvicorn.Server(cfg)
        srv.install_signal_handlers = lambda: None  # type: ignore[method-assign]
        servers.append(srv)

    async with app.router.lifespan_context(app):
        logger.info("Listening on shared port %s and dedicated role ports %s", settings.port, sorted(ROLE_PORT_MAP))
        loop = asyncio.get_running_loop()

        def _trigger_shutdown() -> None:
            for srv in servers:
                srv.should_exit = True

        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                loop.add_signal_handler(sig, _trigger_shutdown)
            except (NotImplementedError, RuntimeError):
                signal.signal(sig, lambda *_args: _trigger_shutdown())

        await asyncio.gather(*(srv.serve() for srv in servers))


if __name__ == "__main__":
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(serve_all_ports())
