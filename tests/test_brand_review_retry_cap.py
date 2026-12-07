"""Background review sync must stop retrying a permanently failing action."""
import os
import unittest
from types import SimpleNamespace as N
from unittest.mock import AsyncMock, patch

os.environ.setdefault('TELEGRAM_BOT_TOKEN', '123:test')

from bot import brand_review


class RetryCapTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        # Preserve coverage for dormant legacy helpers; production is group-only.
        enabled = patch('bot.brand_sheets.SHEETS_ENABLED', True)
        enabled.start()
        self.addCleanup(enabled.stop)

    async def test_blocked_applicant_is_not_retried_forever(self):
        bot = N(edit_message_text=AsyncMock(),
                send_message=AsyncMock(side_effect=RuntimeError('blocked')),
                delete_message=AsyncMock(side_effect=RuntimeError('gone')))
        context = N(bot_data={}, bot=bot, application=None)
        review = brand_review.stage_review(context, {}, 'TF-000009', 'tashkent', -1001,
                                           '<b>Ariza</b>', 2001)
        review.update(message_id=10, status='rejected')
        for _ in range(brand_review.MAX_SYNC_ATTEMPTS + 15):
            await brand_review.sync_all(context)
        self.assertEqual(bot.send_message.await_count, brand_review.MAX_SYNC_ATTEMPTS)
        self.assertEqual(bot.delete_message.await_count, brand_review.MAX_SYNC_ATTEMPTS)
        self.assertEqual(bot.edit_message_text.await_count, 1)


if __name__ == '__main__':
    unittest.main()
