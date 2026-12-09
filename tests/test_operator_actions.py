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
                         [['op:ready:9', 'op:progress:9'], ['op:download:9'], ['op:delete:9']])
        for review in (False, True):
            labels = ' '.join(b.text for row in operator.build_operator_keyboard(9, review=review).inline_keyboard
                              for b in row)
            for removed in ('Chala rasm', 'Boshqa park'):
                self.assertNotIn(removed, labels)

    async def test_removed_actions_from_old_buttons_change_nothing(self):
        for action in ('incomplete', 'otherpark', 'other'):
            bot, ctx, key, msg = self.setup_case()
            update = _update(f'op:{action}:9', msg)
            update.callback_query.answer = AsyncMock()
            await operator.on_operator_button(update, ctx)
            update.callback_query.answer.assert_awaited_once()
            self.assertTrue(update.callback_query.answer.await_args.kwargs.get('show_alert'))
            self.assertEqual((bot.sent, bot.deletes, bot.copies), ([], [], []))
            self.assertIn(key, ctx.bot_data['applications'])

    async def test_delete_is_exact_and_notifies_rejection(self):
        bot, ctx, key, msg = self.setup_case()
        other = operator.register_application(ctx, applicant_id=9, region='tashkent',
            kind='driver', group_chat_id=-1001, photo_msg_ids=[30], kb_msg_id=40)
        await operator.on_operator_button(_update('op:delete:9', msg), ctx)
        self.assertEqual([x['message_id'] for x in bot.deletes], [10,11,12,20])
        self.assertNotIn(key, ctx.bot_data['applications'])
        self.assertIn(other, ctx.bot_data['applications'])
        self.assertEqual((bot.copies, bot.batch_copies), ([],[]))
        self.assertEqual(len(bot.sent), 1)
        self.assertEqual(bot.sent[0]['chat_id'], 9)
        self.assertIn('qabul qilinmadi', bot.sent[0]['text'])

    async def test_ready_notifies_completion(self):
        bot, ctx, key, msg = self.setup_case()
        with patch('bot.handlers.operator.archive_group', return_value='-3001'):
            await operator.on_operator_button(_update('op:ready:9', msg), ctx)
        self.assertNotIn(key, ctx.bot_data['applications'])
        self.assertEqual(len(bot.sent), 1)
        self.assertIn('ish yakunlandi', bot.sent[0]['text'])

    async def test_delete_rejects_wrong_message_and_non_admin(self):
        for wrong in (True, False):
            bot, ctx, key, msg = self.setup_case()
            if wrong:
                msg.message_id = 21
            else:
                bot.get_chat_member = AsyncMock(return_value=N(status='member'))
            await operator.on_operator_button(_update('op:delete:9', msg), ctx)
            self.assertEqual(bot.deletes, [])
            self.assertIn(key, ctx.bot_data['applications'])

    async def test_delete_requires_durable_checkpoint(self):
        bot, ctx, key, msg = self.setup_case()
        with patch('bot.queue_moves.checkpoint', new_callable=AsyncMock, return_value=False):
            await operator.on_operator_button(_update('op:delete:9', msg), ctx)
        self.assertEqual(bot.deletes, [])
        self.assertIn(key, ctx.bot_data['applications'])

    async def test_saved_old_callback_works_after_restart(self):
        import tempfile
        from pathlib import Path
        from telegram.ext import ExtBot
        from bot.secure_persistence import SecurePersistence
        bot, ctx, key, msg = self.setup_case()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'bot_persistence.pkl'
            first = SecurePersistence(path)
            first.set_bot(ExtBot('123:TEST'))
            await first.get_bot_data()
            await first.update_bot_data(ctx.bot_data)
            await first.flush()
            second = SecurePersistence(path)
            second.set_bot(ExtBot('123:TEST'))
            restarted = N(bot=bot, bot_data=await second.get_bot_data())
            await operator.on_operator_button(_update('op:delete:9', msg), restarted)
            self.assertNotIn(key, restarted.bot_data['applications'])
            self.assertEqual([x['message_id'] for x in bot.deletes], [10,11,12,20])
            self.assertEqual(len(bot.sent), 1)

    async def test_partial_delete_retries_without_deleting_other_records(self):
        from telegram.error import BadRequest
        bot, ctx, key, msg = self.setup_case()
        original = bot.delete_message
        async def fail_one(**kwargs):
            if kwargs['message_id'] == 11:
                raise BadRequest("Message can't be deleted")
            await original(**kwargs)
        bot.delete_message = fail_one
        await operator.on_operator_button(_update('op:delete:9', msg), ctx)
        self.assertIn(key, ctx.bot_data['applications'])
        self.assertEqual(ctx.bot_data['applications'][key]['deleted_source_ids'], [10])
        self.assertEqual(bot.sent, [])
        bot.delete_message = original
        await operator.on_operator_button(_update('op:delete:9', msg), ctx)
        self.assertEqual([x['message_id'] for x in bot.deletes], [10,11,12,20])
        self.assertNotIn(key, ctx.bot_data['applications'])

    async def test_reply_command_refreshes_only_one_legacy_card(self):
        bot, ctx, key, msg = self.setup_case()
        record = ctx.bot_data['applications'].pop(key)
        ctx.bot_data['app_messages'] = {9: record}
        ctx.bot_data['progress_state'] = {key: True}
        bot.edit_message_reply_markup = AsyncMock()
        command = FakeMessage(90, -1001)
        command.reply_to_message = msg
        update = N(message=command, effective_chat=N(id=-1001), effective_user=N(id=7))
        await operator.application_buttons_command(update, ctx)
        call = bot.edit_message_reply_markup.await_args.kwargs
        self.assertEqual((call['chat_id'], call['message_id']), (-1001,20))
        actions = [b.callback_data for row in call['reply_markup'].inline_keyboard for b in row]
        self.assertIn('op:delete:9', actions)
        self.assertIn(key, ctx.bot_data['applications'])
        self.assertEqual(bot.deletes, [])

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
