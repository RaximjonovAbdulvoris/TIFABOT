"""Offline coverage: no Telegram requests and no real application data."""
import os
import unittest
import tempfile
from pathlib import Path
from types import SimpleNamespace as N
from unittest.mock import AsyncMock, patch

for key in ("TELEGRAM_BOT_TOKEN", "DRIVER_GROUP_1", "DRIVER_GROUP_2",
            "DRIVER_GROUP_3", "DRIVER_GROUP_4", "BRAND_GROUP"):
    os.environ.setdefault(key, "123:test" if key == "TELEGRAM_BOT_TOKEN" else "-1001")

from telegram.error import TelegramError
from telegram.ext import ApplicationHandlerStop, ConversationHandler

from bot import regions, subscription
from bot.handlers import brand, driver, start
from bot.main import build_application_conversation, intercept_pending_reply


def context(region=None):
    return N(
        user_data={"region": region} if region else {},
        bot_data={},
        bot=N(
            get_chat_member=AsyncMock(return_value=N(status="member")),
            send_message=AsyncMock(return_value=N(message_id=90)),
            send_media_group=AsyncMock(return_value=[N(message_id=80), N(message_id=81)]),
        ),
    )


def update(text=""):
    message = N(
        text=text, message_id=1, reply_text=AsyncMock(), reply_photo=AsyncMock(),
        contact=None,
    )
    return N(
        message=message, effective_message=message, callback_query=None,
        effective_chat=N(id=123, type="private"),
        effective_user=N(id=123, full_name="Test Applicant", username="test_applicant"),
    )


def callback(data):
    result = update()
    result.callback_query = N(
        data=data, message=result.message, answer=AsyncMock(),
        edit_message_text=AsyncMock(), edit_message_reply_markup=AsyncMock(),
    )
    return result


CONTACTS = {
    "tashkent": {"phone": "+998 00 000-00-01", "telegram": "@test_tashkent",
                 "channel_url": "https://t.me/test_channel", "instagram": "test_insta"},
    "namangan": {"phone": "+998 00 000-00-01", "telegram": "@test_namangan_admin",
                 "channel_url": "https://t.me/test_channel", "instagram": "test_insta"},
}
OFFICES = {
    "tashkent": {"address": "Test ko‘chasi, 1-uy", "landmark": "Test mo‘ljal",
                 "map_url": "https://example.com/tashkent"},
    "namangan": {"address": "", "landmark": "Namangan mo‘ljal",
                 "map_url": "https://example.com/namangan"},
}


class RegionalTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        base = Path(temporary.name)
        for name in ("office.png", "office_tashkent.png"):
            (base / name).write_bytes(b"offline mocked photo bytes")
        for attribute, name in (("OFFICE_PHOTO", "office.png"),
                                ("TASHKENT_OFFICE_PHOTO", "office_tashkent.png")):
            patcher = patch.object(start, attribute, base / name)
            patcher.start()
            self.addCleanup(patcher.stop)
        channel = ("@test_channel", "https://t.me/test_channel", "Kanalga obuna bo‘lish")
        group = ("@test_namangan", "https://t.me/test_namangan", "Namangan guruhiga qo‘shilish")
        for attribute, value in (("DEFAULT_REQUIRED_CHATS", (channel,)),
                                 ("NAMANGAN_REQUIRED_CHATS", (channel, group))):
            patcher = patch.object(subscription, attribute, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        for store, values in ((start.CONTACTS, CONTACTS), (start.OFFICES, OFFICES)):
            patcher = patch.dict(store, values)
            patcher.start()
            self.addCleanup(patcher.stop)






    async def test_both_city_menus_have_all_sections(self):
        def buttons(region):
            return [button.text for row in start.main_keyboard(region).keyboard for button in row]
        for city in ("namangan", "tashkent"):
            self.assertEqual([label.removeprefix(prefix) for label, prefix in zip(
                buttons(city), ('🚕 ', '', '🎨 ', '⚡ ', '📞 ', '📍 '))], [
                start.MENU_DRIVER, start.MENU_KONKURS, start.MENU_BRAND, start.MENU_SPECTRE,
                start.MENU_CONTACT, start.MENU_OFFICE,
            ])
            msg = update()
            await start.show_menu(msg, context(city))
            text = msg.message.reply_text.call_args.args[0]
            self.assertNotIn("filial", text)
            self.assertIn(regions.region_name(city), text)
            self.assertIn("Spectre Energy", text)

    async def test_tashkent_office_and_contact_are_city_specific(self):
        msg = update()
        msg.message.reply_photo.return_value = N(photo=[N(file_id="tashkent-office")])
        await start.show_office(msg, context("tashkent"))
        msg.message.reply_text.assert_not_awaited()
        office = msg.message.reply_photo.call_args
        self.assertEqual(office.kwargs["photo"].name, str(start.TASHKENT_OFFICE_PHOTO))
        self.assertIn(start.BRAND_NAME, office.kwargs["caption"])
        self.assertIn("Test ko‘chasi, 1-uy", office.kwargs["caption"])
        self.assertIn("Test mo‘ljal", office.kwargs["caption"])
        self.assertEqual(office.kwargs["reply_markup"].inline_keyboard[0][0].url,
                         "https://example.com/tashkent")
        await start.show_contact(msg, context("tashkent"))
        contact = msg.message.reply_text.call_args.args[0]
        self.assertIn("+998 00 000-00-01", contact)
        self.assertIn(start.BRAND_NAME, contact)
        self.assertNotIn("@test_namangan_admin", contact)

    async def test_city_contacts_share_links_and_single_phone_with_distinct_telegram(self):
        for city, telegram in (("namangan", "@test_namangan_admin"),
                               ("tashkent", "@test_tashkent")):
            msg = update()
            await start.show_contact(msg, context(city))
            text = msg.message.reply_text.call_args.args[0]
            self.assertEqual(text,
                f"<b>{regions.region_name(city)} — bog‘lanish</b>\n\n"
                "📞 Aloqa: +998 00 000-00-01\n"
                f"✈️ Telegram: {telegram}\n"
                "📢 Telegram kanal: https://t.me/test_channel\n"
                '📸 Instagram: <a href="https://www.instagram.com/test_insta/">@test_insta</a>')

    async def test_missing_contact_and_office_show_pending_notice(self):
        with patch.dict(start.CONTACTS, {"tashkent": {}}), patch.dict(start.OFFICES, {"tashkent": {}}):
            msg = update()
            await start.show_contact(msg, context("tashkent"))
            self.assertIn(start.PENDING_INFO, msg.message.reply_text.call_args.args[0])
            self.assertIn(start.PENDING_INFO, start.office_text("tashkent"))
            self.assertIsNone(start.office_keyboard("tashkent"))

    async def test_office_photo_caches_are_separate_and_refresh_after_image_change(self):
        msg, ctx = update(), context("namangan")
        msg.message.reply_photo.return_value = N(photo=[N(file_id="namangan-photo")])
        await start.show_office(msg, ctx)
        ctx.user_data["region"] = "tashkent"
        msg.message.reply_photo.return_value = N(photo=[N(file_id="tashkent-photo")])
        await start.show_office(msg, ctx)
        self.assertEqual(msg.message.reply_photo.call_args.kwargs["photo"].name,
                         str(start.TASHKENT_OFFICE_PHOTO))
        self.assertEqual(ctx.bot_data["office_photo_file_id"], "namangan-photo")
        await start.show_office(msg, ctx)
        self.assertEqual(msg.message.reply_photo.call_args.kwargs["photo"], "tashkent-photo")
        ctx.bot_data["tashkent_office_photo_hash"] = "outdated-image-hash"
        await start.show_office(msg, ctx)
        self.assertEqual(msg.message.reply_photo.call_args.kwargs["photo"].name,
                         str(start.TASHKENT_OFFICE_PHOTO))
        ctx.user_data["region"] = "namangan"
        await start.show_office(msg, ctx)
        self.assertEqual(msg.message.reply_photo.call_args.kwargs["photo"], "namangan-photo")

    async def test_namangan_office_and_contact_are_preserved(self):
        msg, ctx = update(), context("namangan")
        msg.message.reply_photo.return_value = N(photo=[N(file_id="offline-office")])
        await start.show_office(msg, ctx)
        office = msg.message.reply_photo.call_args
        self.assertIn(start.BRAND_NAME, office.kwargs["caption"])
        self.assertEqual(office.kwargs["reply_markup"].inline_keyboard[0][0].url,
                         "https://example.com/namangan")
        await start.show_office(msg, ctx)
        self.assertEqual(msg.message.reply_photo.call_args.kwargs["photo"], "offline-office")
        await start.show_contact(msg, ctx)
        self.assertIn(start.contact_text("namangan"), msg.message.reply_text.call_args.args[0])


    async def test_all_forms_need_confirmed_region(self):
        for handler in (driver.start_driver, brand.start_brand, brand.start_spectre):
            ctx = context()
            result = await handler(update(), ctx)
            self.assertEqual(result, ConversationHandler.END)
            ctx.bot.get_chat_member.assert_not_awaited()
            ctx.bot.send_message.assert_not_awaited()

    async def test_missing_tashkent_routes_do_not_collect_or_send(self):
        with patch.dict(os.environ, {
            "TASHKENT_DRIVER_GROUP_1": "", "TASHKENT_DRIVER_GROUP_2": "",
            "TASHKENT_BRAND_GROUP": "", "TASHKENT_SPECTRE_GROUP": "",
        }):
            for handler in (driver.start_driver, brand.start_brand, brand.start_spectre):
                ctx = context("tashkent")
                self.assertEqual(await handler(update(), ctx), ConversationHandler.END)
                ctx.bot.send_message.assert_not_awaited()
                ctx.bot.get_chat_member.assert_not_awaited()
                self.assertEqual(regions.get_region(ctx), "tashkent")

    async def test_namangan_spectre_without_route_does_not_use_other_groups(self):
        with patch.dict(os.environ, {"NAMANGAN_SPECTRE_GROUP": "", "TASHKENT_SPECTRE_GROUP": "-203"}):
            ctx = context("namangan")
            self.assertEqual(await brand.start_spectre(update(), ctx), ConversationHandler.END)
            ctx.bot.get_chat_member.assert_not_awaited()
            ctx.bot.send_message.assert_not_awaited()

    async def test_shared_membership_gate_fails_closed(self):
        ctx = context("tashkent")
        ctx.bot.get_chat_member.return_value = N(status="left")
        self.assertFalse(await subscription.require_subscription(update(), ctx, callback_data="test"))
        ctx.bot.get_chat_member.side_effect = TelegramError("unavailable")
        self.assertFalse(await subscription.require_subscription(update(), ctx, callback_data="test"))
        self.assertEqual(ctx.bot.get_chat_member.call_args.kwargs["chat_id"], "@test_channel")

    async def test_brand_and_spectre_full_question_flow_routes_by_region_and_kind(self):
        destinations = {("namangan", "brand"): "-201", ("tashkent", "brand"): "-202",
                        ("tashkent", "spectre"): "-203", ("namangan", "spectre"): "-204"}
        with patch("bot.regions.BRAND_GROUP", "-201"), patch.dict(os.environ, {
            "TASHKENT_BRAND_GROUP": "-202", "TASHKENT_SPECTRE_GROUP": "-203",
            "NAMANGAN_SPECTRE_GROUP": "-204",
        }):
            for (region, kind), destination in destinations.items():
                ctx = context(region)
                result = await (brand.start_spectre if kind == "spectre" else brand.start_brand)(update(), ctx)
                if kind == "brand":
                    self.assertEqual(result, brand.BRAND_WARN)
                    await brand.brand_warn(update(), ctx)
                else:
                    self.assertEqual(result, brand.BRAND_NAME)
                for handler, answer in (
                    (brand.brand_get_name, "Test Applicant"),
                    (brand.brand_get_phone, "+998901234567"),
                    (brand.brand_get_model, "Cobalt"),
                    (brand.brand_get_year, "2020"),
                    (brand.brand_get_color, "Oq"),
                    (brand.brand_get_plate, "01A123BC"),
                ):
                    await handler(update(answer), ctx)
                self.assertEqual(str(ctx.bot.send_message.call_args.kwargs["chat_id"]), destination)
                markup = ctx.bot.send_message.call_args.kwargs["reply_markup"]
                self.assertEqual(len(markup.inline_keyboard[0]), 2)
                self.assertFalse(ctx.bot_data.get('brand_sheets_outbox'))
                review = next(iter(ctx.bot_data['brand_reviews'].values()))
                self.assertEqual(review['status'], 'pending')
                self.assertEqual(review['kind'], kind)
                self.assertFalse(ctx.bot_data.get("applications"))
                self.assertFalse(ctx.bot_data.get("app_messages"))
                self.assertEqual(ctx.user_data, {"region": region})

    async def test_driver_routes_and_registers_separate_branch(self):
        with patch("bot.regions.DRIVER_GROUPS", ["-301"]), patch.dict(os.environ, {
            "TASHKENT_DRIVER_GROUP_1": "-302", "TASHKENT_DRIVER_GROUP_2": "",
        }), patch("bot.handlers.driver.next_index", return_value=0):
            for region, destination in (("namangan", "-301"), ("tashkent", "-302")):
                ctx = context(region)
                self.assertEqual(await driver.start_driver(update(), ctx), driver.PHONE)
                ctx.user_data.update({
                    "name": "Test", "phone": "+998901234567", "car_plate": "01A123BC",
                    "user_id": 123, "passport_front": "photo1", "passport_back": "photo2",
                    "selfie": "photo3", "litsenziya": "photo4",
                })
                await driver._send_to_driver_group(ctx)
                self.assertEqual(str(ctx.bot.send_message.call_args.kwargs["chat_id"]), destination)
                self.assertTrue(all(str(call.kwargs["chat_id"]) == destination
                                    for call in ctx.bot.send_media_group.call_args_list))
                record = next(iter(ctx.bot_data["applications"].values()))
                self.assertEqual(record["region"], region)

    async def test_cancel_keeps_region_but_clears_form(self):
        ctx = context("tashkent")
        ctx.user_data["b_name"] = "partial"
        await start.cancel(update(), ctx)
        self.assertEqual(ctx.user_data, {"region": "tashkent"})

    async def test_pending_reply_does_not_also_become_form_answer(self):
        ctx = context("tashkent")
        ctx.bot_data["pending_user_replies"] = {123: "test"}
        with patch("bot.main.on_user_reply_message", new_callable=AsyncMock) as reply:
            with self.assertRaises(ApplicationHandlerStop):
                await intercept_pending_reply(update("My reply"), ctx)
            reply.assert_awaited_once()
        await intercept_pending_reply(update(start.MENU_REGION), ctx)
        self.assertNotIn(123, ctx.bot_data["pending_user_replies"])

    def test_single_conversation_has_both_nonoverlapping_state_sets(self):
        conversation = build_application_conversation()
        self.assertIn(driver.NAME, conversation.states)
        self.assertIn(brand.BRAND_NAME, conversation.states)
        self.assertTrue(conversation.allow_reentry)


    async def test_start_opens_menu_without_city_selection(self):
        ctx, msg = context(), update('/start')
        await start.start(msg, ctx)
        self.assertEqual(regions.get_region(ctx), regions.NAMANGAN)
        text = msg.message.reply_text.await_args.args[0]
        self.assertIn(start.BRAND_NAME, text)
        self.assertNotIn('Toshkent', text)
        self.assertNotIn('Namangan', text)
        self.assertEqual(len(msg.message.reply_text.await_args_list), 1)
        labels = [b.text for row in start.main_keyboard(regions.NAMANGAN).keyboard for b in row]
        self.assertFalse(any(start.MENU_REGION in label for label in labels))
        self.assertFalse(start._region_choices('old').inline_keyboard)

    async def test_old_region_callback_cannot_change_application(self):
        ctx = context('namangan')
        ctx.user_data['b_name'] = 'Existing Applicant'
        await start.on_region_choice(callback('region:pick:tashkent:old'), ctx)
        self.assertEqual(ctx.user_data, {'region': 'namangan', 'b_name': 'Existing Applicant'})


if __name__ == "__main__":
    unittest.main()
