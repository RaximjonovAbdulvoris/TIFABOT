"""Driver form asks only: phone, licence front, registration front and back."""
import unittest
from types import SimpleNamespace as N
from unittest.mock import AsyncMock, patch

from telegram.error import BadRequest
from test_regions import context, update
from bot.handlers import driver
from bot.main import build_application_conversation


def photo(file_id):
    message = update()
    message.message.photo = [N(file_id=file_id)]
    return message


class ShortDriverFormTests(unittest.IsolatedAsyncioTestCase):
    async def test_three_documents_then_submit(self):
        ctx = context('tashkent')
        ctx.user_data['_application_region'] = 'tashkent'
        with patch('bot.handlers.driver._send_prompt', AsyncMock()) as prompt:
            self.assertEqual(await driver.get_phone(update('+998901234567'), ctx), driver.LICENSE_FRONT)
            self.assertEqual(ctx.user_data['phone'], '998901234567')
            self.assertEqual(prompt.await_args.args[3], 'license_front')
            self.assertEqual(await driver.get_license_front(photo('lic'), ctx), driver.TECH_FRONT)
            self.assertEqual(prompt.await_args.args[3], 'tech_front')
            self.assertEqual(await driver.get_tech_front(photo('tf'), ctx), driver.TECH_BACK)
            self.assertEqual(prompt.await_args.args[3], 'tech_back')
        sent = {}

        async def send(context):
            sent.update(context.user_data)
            context.user_data['_application_code'] = 'TF-000001'
        with patch('bot.handlers.driver._send_to_driver_group', side_effect=send):
            result = await driver.get_tech_back(photo('tb'), ctx)
        self.assertEqual(result, driver.ConversationHandler.END)
        self.assertEqual((sent['license_front'], sent['tech_front'], sent['tech_back']), ('lic', 'tf', 'tb'))
        for removed in ('passport_front', 'selfie', 'litsenziya', 'car_photos', 'car_plate'):
            self.assertNotIn(removed, sent)
        self.assertEqual(ctx.user_data, {'region': 'tashkent'})

    async def test_failed_send_offers_retry_without_new_photos(self):
        ctx = context('tashkent')
        ctx.user_data.update(_application_region='tashkent', license_front='lic', tech_front='tf')
        with patch('bot.handlers.driver._send_to_driver_group', AsyncMock(side_effect=BadRequest('x'))):
            self.assertEqual(await driver.get_tech_back(photo('tb'), ctx), driver.SUBMIT_RETRY)
        self.assertEqual(ctx.user_data['tech_back'], 'tb')
        with patch('bot.handlers.driver._send_to_driver_group', AsyncMock()) as sender:
            ctx.user_data['_application_code'] = 'TF-000002'
            self.assertEqual(await driver.submit_retry(update(driver.RETRY_BTN), ctx),
                             driver.ConversationHandler.END)
        sender.assert_awaited_once()

    async def test_old_form_state_continues_with_missing_document(self):
        ctx = context('tashkent')
        ctx.user_data.update(_application_region='tashkent', license_front='lic')
        with patch('bot.handlers.driver._send_prompt', AsyncMock()) as prompt:
            self.assertEqual(await driver.resume_legacy_step(photo('selfie'), ctx), driver.TECH_FRONT)
        self.assertEqual(prompt.await_args.args[3], 'tech_front')

    async def test_card_has_no_plate_line_for_new_forms(self):
        ctx = context('tashkent')
        ctx.user_data.update(_application_region='tashkent', user_id=123, phone='998901234567',
                             license_front='lic', tech_front='tf', tech_back='tb')
        with patch('bot.handlers.driver.driver_groups', return_value=['-1001']):
            await driver._send_to_driver_group(ctx)
        text = ctx.bot.send_message.await_args.kwargs['text']
        self.assertNotIn('Avtomobil raqami', text)
        media = ctx.bot.send_media_group.await_args_list
        self.assertEqual(len(media), 1)
        self.assertEqual([item.media for item in media[0].kwargs['media']], ['lic', 'tf', 'tb'])

    def test_retry_state_registered(self):
        conversation = build_application_conversation()
        self.assertIn(driver.SUBMIT_RETRY, conversation.states)


if __name__ == '__main__':
    unittest.main()
