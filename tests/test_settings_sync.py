import os
import tempfile
import unittest

from bili_api import BiliAPI, DEFAULT_USER_AGENT
from config import ConfigManager
from download_engine import DownloadEngine
from utils.media_extras import convert_subtitle, danmaku_to_ass
from utils.auto_select import annotate_auto_select_items, get_auto_selected_items


class _Config:
    def __init__(self, **values):
        self.values = values

    def get(self, key, default=None):
        return self.values.get(key, default)


class _Logger:
    def __init__(self):
        self.messages = []

    def log(self, message):
        self.messages.append(message)


class SettingsSyncTests(unittest.TestCase):
    def test_new_settings_are_defaulted_for_existing_config_files(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = os.path.join(temp_dir, "settings.json")
            with open(path, "w", encoding="utf-8") as stream:
                stream.write("{}")

            config = ConfigManager(path)

            self.assertEqual(config.get("monitor_clipboard"), False)
            self.assertEqual(config.get("duplicate_download_resolution"), "skip")
            self.assertEqual(config.get("display_scaling"), "system")
            self.assertEqual(config.get("auto_select_conditions"), {
                "user_uploads": 0, "bangumi": 0, "other": 0,
            })

    def test_duplicate_download_policy_can_allow_existing_urls(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            previous_dir = os.getcwd()
            os.chdir(temp_dir)
            try:
                engine = DownloadEngine(_Config(), _Logger(), object())
                task = ("https://www.bilibili.com/video/BV1xx", "title")

                self.assertEqual(engine.add_tasks_batch([task]), 1)
                self.assertTrue(engine.has_active_duplicates([task]))
                self.assertEqual(engine.add_tasks_batch([task]), 0)
                self.assertEqual(engine.add_tasks_batch([task], allow_duplicates=True), 1)
            finally:
                os.chdir(previous_dir)

    def test_batch_numbering_modes(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            previous_dir = os.getcwd()
            os.chdir(temp_dir)
            try:
                config = _Config(numbering_type="batch", global_starting_number=10)
                config.set = lambda key, value: config.values.__setitem__(key, value)
                engine = DownloadEngine(config, _Logger(), object())
                tasks = [
                    ("url-1", "first", 0, "", 0, 0, 0, "", "", "", 7),
                    ("url-2", "second", 0, "", 0, 0, 0, "", "", "", 8),
                ]

                engine.add_tasks_batch(tasks)
                self.assertEqual([item["number"] for item in engine.queue], [1, 2])

                config.values["numbering_type"] = "parse"
                engine.queue.clear()
                engine.add_tasks_batch(tasks)
                self.assertEqual([item["number"] for item in engine.queue], [7, 8])

                config.values["numbering_type"] = "global"
                engine.queue.clear()
                engine.add_tasks_batch(tasks)
                self.assertEqual([item["number"] for item in engine.queue], [10, 11])
                self.assertEqual(config.get("global_starting_number"), 12)
                self.assertEqual(engine.add_tasks_batch(tasks), 0)
                self.assertEqual(config.get("global_starting_number"), 12)
            finally:
                os.chdir(previous_dir)

    def test_filename_template_substitutes_values_and_falls_back_when_invalid(self):
        logger = _Logger()
        engine = object.__new__(DownloadEngine)
        engine.config = _Config(filename_template="{number}_{uploader}_{title}")
        engine.logger = logger
        task = {
            "number": 7,
            "uploader": "UP/name",
            "title": "A: B",
        }

        self.assertEqual(engine._render_filename(task), "7_UP_name_A_ B")

        engine.config = _Config(filename_template="{missing}")
        self.assertEqual(engine._render_filename(task), "A_ B")
        self.assertTrue(logger.messages)

    def test_custom_user_agent_resets_to_the_application_default(self):
        api = BiliAPI(validate=False)

        api.set_user_agent("CustomAgent/1.0")
        self.assertEqual(api.session.headers["User-Agent"], "CustomAgent/1.0")

        api.set_user_agent("")
        self.assertEqual(api.session.headers["User-Agent"], DEFAULT_USER_AGENT)

    def test_conditional_auto_selection_selects_target_or_whole_group(self):
        items = [
            {"url": "one", "_auto_select_group": "user_uploads",
             "_auto_select_target": True},
            {"url": "two", "_auto_select_group": "user_uploads",
             "_auto_select_target": False},
            {"url": "three", "_auto_select_group": "other"},
        ]
        conditions = {"user_uploads": 0, "bangumi": 1, "other": 0}

        self.assertEqual(
            get_auto_selected_items(items, "conditional", conditions),
            [items[0]],
        )
        conditions["user_uploads"] = 1
        self.assertEqual(
            get_auto_selected_items(items, "conditional", conditions),
            items[:2],
        )

    def test_link_target_matching_handles_video_pages_and_episodes(self):
        pages = [
            {"url": "https://www.bilibili.com/video/BV1abc?p=1"},
            {"url": "https://www.bilibili.com/video/BV1abc?p=2"},
        ]
        annotate_auto_select_items(pages, "https://www.bilibili.com/video/BV1abc?p=2")
        self.assertEqual(
            [item["_auto_select_target"] for item in pages],
            [False, True],
        )

        episodes = [
            {"url": "https://www.bilibili.com/bangumi/play/ep123"},
            {"url": "https://www.bilibili.com/bangumi/play/ep456"},
        ]
        annotate_auto_select_items(
            episodes, "https://www.bilibili.com/bangumi/play/ep456")
        self.assertEqual(
            [item["_auto_select_target"] for item in episodes],
            [False, True],
        )

    def test_ass_style_settings_are_applied_to_converted_files(self):
        danmaku = danmaku_to_ass(
            "<i></i>", font="Test,Font", font_size=42, opacity=0.7)
        self.assertIn("Style: Danmaku,Test Font,42,", danmaku)
        self.assertIn("&H4CFFFFFF", danmaku)

        subtitle, extension = convert_subtitle(
            "1\n00:00:01,000 --> 00:00:02,000\nHello",
            "ass", font="Subtitle Font", font_size=48)
        self.assertEqual(extension, "ass")
        self.assertIn("Style: Default,Subtitle Font,48,", subtitle)


if __name__ == "__main__":
    unittest.main()
