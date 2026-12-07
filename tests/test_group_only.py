"""Group-only mode must also block persisted exports and old review buttons."""
import copy
import os
import unittest
from types import SimpleNamespace as N
from unittest.mock import AsyncMock, patch

os.environ.setdefault('TELEGRAM_BOT_TOKEN', '123:test')
from bot import brand_review, brand_sheets


class GroupOnlyTests(unittest.IsolatedAsyncioTestCase):
    async def test_pending_approved_exports_are_retained_without_network(self):
        data = {'brand_sheets_outbox': {'TF-000001': {
            'status': 'pending', 'approved': True, 'payload': {'kind': 'brand'}}},
            'applications': {'driver': {'kb_msg_id': 123}}}
        before = copy.deepcopy(data)
        ctx = N(bot_data=data)
        with patch.object(brand_sheets.httpx, 'AsyncClient') as client:
            await brand_sheets.flush(ctx)
            brand_sheets.enqueue(ctx, {}, None, 'TF-000002', 'namangan', approved=True)
            await brand_sheets.post_export(None, 'url', 'secret', {})
        client.assert_not_called()
        self.assertEqual(data, before)

    async def test_old_review_buttons_neither_delete_nor_export(self):
        for action in ('approve', 'reject'):
            query = N(data=f'brand-review:{action}:TF-000001', answer=AsyncMock())
            ctx = N(bot_data={'brand_reviews': {'TF-000001': {'status': 'pending'}}})
            before = copy.deepcopy(ctx.bot_data)
            await brand_review.on_review(N(callback_query=query), ctx)
            query.answer.assert_awaited_once()
            self.assertEqual(ctx.bot_data, before)
