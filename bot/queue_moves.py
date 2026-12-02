"""Durable state checkpoints used before any irreversible Telegram action."""
import logging

logger = logging.getLogger(__name__)


async def checkpoint(context):
    application = getattr(context, 'application', None)
    if application is None or application.persistence is None:
        return True
    try:
        await application.update_persistence()
        await application.persistence.flush()
        return True
    except Exception:
        logger.error('Application state could not be saved; source cleanup is blocked.')
        return False
