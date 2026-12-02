"""APPLICATION_GROUP sends every application from both cities to one group."""
import os
import unittest
from unittest.mock import patch

os.environ.setdefault('TELEGRAM_BOT_TOKEN', '123:test')

from bot import regions


class SingleGroupTests(unittest.TestCase):
    def test_one_group_for_all_kinds_and_cities(self):
        with patch.dict(os.environ, {'APPLICATION_GROUP': '-1009'}), \
                patch('bot.route_settings.read_settings', return_value={}):
            for city in ('tashkent', 'namangan'):
                self.assertEqual(regions.driver_groups(city), ['-1009'])
                self.assertEqual(regions.application_group(city, 'brand'), '-1009')
                self.assertEqual(regions.application_group(city, 'spectre'), '-1009')
            self.assertEqual(regions.driver_groups('unknown'), [])
            self.assertEqual(regions.application_group('tashkent', 'driver'), '')

    def test_one_archive_for_both_cities(self):
        with patch.dict(os.environ, {'APPLICATION_GROUP': '-1009', 'TASHKENT_ARCHIVE_GROUP': ''}), \
                patch('bot.route_settings.read_settings', return_value={}), \
                patch('bot.regions.ARCHIVE_GROUP', '-1010'):
            self.assertEqual(regions.archive_group('tashkent'), '-1010')
            self.assertEqual(regions.archive_group('namangan'), '-1010')

    def test_per_city_groups_still_work_without_single_group(self):
        with patch.dict(os.environ, {'APPLICATION_GROUP': '', 'TASHKENT_BRAND_GROUP': '-1002'}), \
                patch('bot.route_settings.read_settings', return_value={}):
            self.assertEqual(regions.application_group('tashkent', 'brand'), '-1002')


if __name__ == '__main__':
    unittest.main()
