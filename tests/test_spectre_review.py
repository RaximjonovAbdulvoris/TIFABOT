import copy
import os
import unittest
from types import SimpleNamespace as N
from unittest.mock import AsyncMock, patch

os.environ.setdefault('TELEGRAM_BOT_TOKEN', '123:offline')
from bot import spectre_review as review


class SpectreReviewTests(unittest.IsolatedAsyncioTestCase):
    def setup(self):
        ctx = N(bot_data={}, bot=N(get_chat_member=AsyncMock(return_value=N(status='administrator')),
                edit_message_text=AsyncMock()), application=None)
        record = review.stage(ctx, {'b_name':'Name', 'b_phone':'+998901234567', 'b_model':'Cobalt',
            'b_year':'2020', 'b_color':'Oq', 'b_plate':'01 a 123 bc'}, 'TF-000001', -1001, '<b>Ariza</b>')
        record['message_id'] = 12
        query = N(data='spectre:approve:TF-000001', message=N(message_id=12), answer=AsyncMock())
        update = N(callback_query=query, effective_chat=N(id=-1001,type='supergroup'),effective_user=N(id=7))
        return ctx, record, update

    def test_plate_normalization_and_stable_payload(self):
        ctx, record, _ = self.setup()
        self.assertEqual(record['payload']['fields']['plate'], '01A123BC')
        self.assertEqual(record['payload']['kind'], 'spectre')
        self.assertIn('created_at', record['payload'])

    async def test_approval_is_required_and_exports_once(self):
        ctx, record, update = self.setup()
        with patch.object(review, 'configuration', return_value=('url','secret')), patch.object(review, 'post_export', AsyncMock()) as send:
            await review.flush(ctx)
            send.assert_not_awaited()
            await review.on_review(update, ctx)
            self.assertEqual(record['status'], 'approved')
            await review.flush(ctx)
            await review.flush(ctx)
            await review.on_review(update, ctx)
            send.assert_awaited_once()
            self.assertEqual(record['status'], 'exported')

    async def test_rejection_never_exports_or_deletes_data(self):
        ctx, record, update = self.setup()
        update.callback_query.data = 'spectre:reject:TF-000001'
        await review.on_review(update, ctx)
        with patch.object(review, 'configuration', return_value=('url','secret')), patch.object(review, 'post_export', AsyncMock()) as send:
            await review.flush(ctx)
            send.assert_not_awaited()
        self.assertEqual(record['status'], 'rejected')
        self.assertIn('payload', record)

    async def test_wrong_message_and_non_admin_cannot_approve(self):
        ctx, record, update = self.setup()
        update.callback_query.message.message_id = 99
        await review.on_review(update, ctx)
        self.assertEqual(record['status'], 'pending')
        update.callback_query.message.message_id = 12
        ctx.bot.get_chat_member.return_value.status = 'member'
        await review.on_review(update, ctx)
        self.assertEqual(record['status'], 'pending')

    async def test_failed_checkpoint_rolls_back_decision(self):
        ctx, record, update = self.setup()
        with patch.object(review, 'checkpoint', AsyncMock(return_value=False)):
            await review.on_review(update, ctx)
        self.assertEqual(record['status'], 'pending')

    async def test_delivery_failure_keeps_same_payload_for_retry(self):
        ctx, record, update = self.setup()
        await review.on_review(update, ctx)
        payload = copy.deepcopy(record['payload'])
        with patch.object(review, 'configuration', return_value=('url','secret')), patch.object(review, 'post_export', AsyncMock(side_effect=ValueError)):
            await review.flush(ctx)
        self.assertEqual(record['status'], 'approved')
        self.assertEqual(record['payload'], payload)

    async def test_missing_configuration_keeps_approval_pending(self):
        ctx, record, update = self.setup()
        await review.on_review(update, ctx)
        with patch.object(review, 'configuration', return_value=None), patch.object(review, 'post_export', AsyncMock()) as send:
            await review.flush(ctx)
        self.assertEqual(record['status'], 'approved')
        send.assert_not_awaited()
