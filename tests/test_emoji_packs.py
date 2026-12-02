import os
from types import SimpleNamespace as N
import unittest
from unittest.mock import AsyncMock, patch

from bot import presentation


class EmojiPackTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        presentation._PACK_ICONS.clear()
        self.addCleanup(presentation._PACK_ICONS.clear)

    async def test_real_set_ids_are_used_and_cached(self):
        assets=[N(emoji='✅',custom_emoji_id='123'),N(emoji='🔴',custom_emoji_id='456')]
        app=N(bot=N(get_sticker_set=AsyncMock(return_value=N(stickers=assets))),bot_data={})
        await presentation.load_emoji_packs(app)
        self.assertEqual(app.bot.get_sticker_set.await_count,len(presentation.PACK_NAMES))
        with patch.dict(os.environ,{'PREMIUM_ICON_READY':''}):
            self.assertNotIn('icon_custom_emoji_id', presentation.button('✅ Tayyor',action='x',icon='READY').api_kwargs)
        self.assertEqual(app.bot_data['premium_pack_icons']['PROGRESS_IDLE'],'456')

    async def test_unavailable_sets_discard_unverified_cached_icons(self):
        app=N(bot=N(get_sticker_set=AsyncMock(side_effect=RuntimeError())),
              bot_data={'premium_pack_icons':{'READY':'123'}})
        await presentation.load_emoji_packs(app)
        self.assertNotIn('READY', presentation._PACK_ICONS)
