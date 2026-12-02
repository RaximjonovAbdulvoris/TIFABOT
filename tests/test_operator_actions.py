import unittest
from types import SimpleNamespace as N
from unittest.mock import AsyncMock, patch
from test_operator_safety import FakeBot, FakeMessage, _update
from bot.handlers import operator


class OperatorActionTests(unittest.IsolatedAsyncioTestCase):
    def setup_case(self):
        bot = FakeBot()
        ctx = N(bot=bot, bot_data={})
        key = operator.register_application(ctx, applicant_id=9, region='tashkent', kind='driver',
                    group_chat_id=-1001, photo_msg_ids=[10,11,12], kb_msg_id=20)
        msg = FakeMessage(20, -1001)
        return bot, ctx, key, msg

    def test_layout_has_only_ready_progress_and_download(self):
        keyboard = operator.build_operator_keyboard(9).inline_keyboard
        self.assertEqual([[b.callback_data for b in row] for row in keyboard],
                         [['op:ready:9', 'op:progress:9'], ['op:download:9']])
        for review in (False, True):
            labels = ' '.join(b.text for row in operator.build_operator_keyboard(9, review=review).inline_keyboard
                              for b in row)
            for removed in ('Chala rasm', 'Boshqa park', 'O‘chirish'):
                self.assertNotIn(removed, labels)

    async def test_removed_actions_from_old_buttons_change_nothing(self):
        for action in ('incomplete', 'otherpark', 'other', 'delete'):
            bot, ctx, key, msg = self.setup_case()
            update = _update(f'op:{action}:9', msg)
            update.callback_query.answer = AsyncMock()
            await operator.on_operator_button(update, ctx)
            update.callback_query.answer.assert_awaited_once()
            self.assertTrue(update.callback_query.answer.await_args.kwargs.get('show_alert'))
            self.assertEqual((bot.sent, bot.deletes, bot.copies), ([], [], []))
            self.assertIn(key, ctx.bot_data['applications'])

    async def test_download_callback_uses_only_the_resolved_application(self):
        bot,ctx,key,msg=self.setup_case()
        with patch('bot.application_download.send_archive', new_callable=AsyncMock) as send:
            await operator.on_operator_button(_update('op:download:9',msg),ctx)
        send.assert_awaited_once_with(bot, ctx.bot_data['applications'][key], -1001, 20)

    async def test_zip_deleted_after_successful_archive(self):
        with patch('bot.application_download.send_archive', new_callable=AsyncMock, return_value=N(message_id=88)):
            bot, ctx, key, msg = self.setup_case()
            await operator.on_operator_button(_update('op:download:9', msg), ctx)
            self.assertEqual(ctx.bot_data['applications'][key]['zip_message_ids'], [88])
            with patch('bot.handlers.operator.archive_group', return_value='-3001'):
                await operator.on_operator_button(_update('op:ready:9', msg), ctx)
            self.assertIn({'chat_id': -1001, 'message_id': 88}, bot.deletes)

    async def test_wrong_message_or_non_admin_cannot_mark_ready(self):
        for wrong_message in (True, False):
            bot,ctx,key,msg=self.setup_case()
            if wrong_message: msg.message_id=21
            else: bot.get_chat_member=AsyncMock(return_value=N(status='member'))
            with patch('bot.handlers.operator.archive_group', return_value='-3001'):
                await operator.on_operator_button(_update('op:ready:9',msg),ctx)
            self.assertEqual(bot.deletes,[])
            self.assertEqual(bot.copies,[])

    async def test_startup_refresh_deduplicates_aliases_and_preserves_progress(self):
        bot,ctx,key,msg=self.setup_case()
        ctx.bot_data['progress_state']={key:True}
        bot.edit_message_reply_markup=AsyncMock()
        await operator.refresh_driver_keyboards(ctx)
        bot.edit_message_reply_markup.assert_awaited_once()
        keyboard=bot.edit_message_reply_markup.await_args.kwargs['reply_markup']
        self.assertTrue(any('🟡' in b.text for row in keyboard.inline_keyboard for b in row))


if __name__ == '__main__':
    unittest.main()
