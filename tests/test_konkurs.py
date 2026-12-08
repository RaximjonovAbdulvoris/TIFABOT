"""Contest form routing and delivery safety, without real Telegram requests."""
import os
import tempfile
import unittest
from types import SimpleNamespace as N
from unittest.mock import AsyncMock, patch

os.environ.setdefault('TELEGRAM_BOT_TOKEN', '123:offline')

from telegram.error import TimedOut
from telegram.ext import ConversationHandler
from bot import regions
from bot.handlers import konkurs, start
from bot.main import build_application_conversation
from bot.route_settings import save_settings


def update(text='', contact=None):
    message = N(text=text, contact=contact, reply_text=AsyncMock())
    return N(message=message, effective_message=message, callback_query=None,
             effective_user=N(id=123, username='test', full_name='Test User'),
             effective_chat=N(id=123, type='private'))


class KonkursTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        env = patch.dict(os.environ, {
            'PERSIST_DIR': temporary.name, 'APPLICATION_GROUP': '-5501708573',
            'BRAND_APPLICATION_GROUP': '-5035006859',
            'SPECTRE_APPLICATION_GROUP': '-5245322643',
            'KONKURS_GROUP': '-5220060983', 'ARCHIVE_GROUP': '-5473999224',
        })
        env.start()
        self.addCleanup(env.stop)
        self.ctx = N(user_data={'region': 'tashkent'}, bot_data={},
                     bot=N(send_message=AsyncMock(return_value=N(message_id=88))))

    async def test_subscription_blocks_contest_until_confirmed(self):
        with patch('bot.handlers.konkurs.require_subscription', AsyncMock(return_value=False)) as gate:
            self.assertEqual(await konkurs.start_konkurs(update(), self.ctx), konkurs.JOIN)
            gate.assert_awaited_once()
        self.assertNotIn('k_region', self.ctx.user_data)
        self.ctx.bot.send_message.assert_not_awaited()
        with patch('bot.handlers.konkurs.require_subscription', AsyncMock(return_value=True)):
            self.assertEqual(await konkurs.start_konkurs(update(), self.ctx), konkurs.NAME)

    async def fill(self, city='Namangan'):
        self.assertEqual(await konkurs.start_konkurs(update(), self.ctx), konkurs.NAME)
        await konkurs.get_name(update('Test <Applicant>'), self.ctx)
        await konkurs.get_phone(update('+998 90 123 45 67'), self.ctx)
        await konkurs.get_orders(update('50'), self.ctx)

    async def test_both_cities_send_plain_text_to_contest_only(self):
        for city in ('Toshkent', 'Namangan'):
            self.ctx.bot.send_message.reset_mock()
            await self.fill(city)
            self.assertEqual(await konkurs.get_date(update('02.12.2026'), self.ctx), ConversationHandler.END)
            args = self.ctx.bot.send_message.await_args.kwargs
            self.assertEqual(args['chat_id'], '-5220060983')
            self.assertNotIn('Shahar:', args['text'])
            self.assertNotIn('Toshkent', args['text'])
            self.assertNotIn('Namangan', args['text'])
            self.assertIn('Buyurtmalar soni: 50', args['text'])
            self.assertIn('Test &lt;Applicant&gt;', args['text'])
            self.assertEqual(len(args['reply_markup'].inline_keyboard[0]), 2)
            self.assertEqual(next(reversed(self.ctx.bot_data['konkurs_reviews'].values()))['status'], 'pending')
            self.assertNotIn('brand_sheets_outbox', self.ctx.bot_data)
            self.assertEqual(self.ctx.user_data, {'region': 'tashkent'})

    async def test_rejects_other_city_order_and_impossible_date(self):
        await konkurs.start_konkurs(update(), self.ctx)
        self.assertEqual(await konkurs.get_city(update('Andijon'), self.ctx), konkurs.NAME)
        await self.fill()
        self.assertEqual(await konkurs.get_orders(update('200'), self.ctx), konkurs.ORDERS)
        self.assertEqual(await konkurs.get_date(update('31.02.2026'), self.ctx), konkurs.DATE)
        self.ctx.bot.send_message.assert_not_awaited()

    async def test_timeout_does_not_resend_same_application(self):
        await self.fill()
        self.ctx.bot.send_message.side_effect = TimedOut()
        self.assertEqual(await konkurs.get_date(update('02.12.2026'), self.ctx), konkurs.DATE)
        await konkurs.get_date(update('02.12.2026'), self.ctx)
        self.ctx.bot.send_message.assert_awaited_once()
        self.assertEqual(self.ctx.user_data['_konkurs_delivery'], 'uncertain')

    async def test_missing_destination_never_uses_driver_group(self):
        with patch.dict(os.environ, {'KONKURS_GROUP': ''}):
            self.assertEqual(await konkurs.start_konkurs(update(), self.ctx), ConversationHandler.END)
        self.ctx.bot.send_message.assert_not_awaited()

    def test_group_types_and_overrides_remain_separate(self):
        save_settings({'KONKURS_GROUP': '-5220060983', 'ARCHIVE_GROUP': '-5473999224'})
        for region in regions.REGION_NAMES:
            self.assertEqual(regions.driver_groups(region), ['-5501708573'])
            self.assertEqual(regions.application_group(region, 'brand'), '-5035006859')
            self.assertEqual(regions.application_group(region, 'spectre'), '-5245322643')
            self.assertEqual(regions.application_group(region, 'konkurs'), '-5220060983')
            self.assertEqual(regions.archive_group(region), '-5473999224')

    def test_contest_state_and_menu_are_registered(self):
        conversation = build_application_conversation()
        self.assertIn(konkurs.CITY, conversation.states)
        self.assertIn(konkurs.DATE, conversation.states)
        keyboard = start.main_keyboard('tashkent')
        self.assertEqual(keyboard.keyboard[1][0].text, start.MENU_KONKURS)
