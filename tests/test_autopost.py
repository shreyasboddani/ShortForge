import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import autopost

LOCAL = timezone(timedelta(hours=-5))


def at(day, hour, minute=0):
    return datetime(2026, 12, day, hour, minute, tzinfo=LOCAL)


class AutopostTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.state = mock.patch.object(autopost, 'STATE', Path(self.folder.name) / 'autopost.json')
        self.state.start()

    def tearDown(self):
        self.state.stop()
        self.folder.cleanup()

    def test_slots_are_spaced_and_stay_in_the_daytime_window(self):
        self.assertEqual(autopost.next_slot(at(10, 10), [], 3), at(10, 10, 10))  # free now: right away
        self.assertEqual(autopost.next_slot(at(10, 10), [at(10, 9)], 3), at(10, 12))
        self.assertEqual(autopost.next_slot(at(10, 2), [], 3), at(10, 9))  # overnight finish waits for 9 AM
        self.assertEqual(autopost.next_slot(at(10, 20), [at(10, 19)], 3), at(11, 9))  # past 9 PM: next morning
        slots, now = [], at(9, 23, 30)
        for _ in range(8):
            slots.append(autopost.next_slot(now, slots, 3))
        self.assertEqual([s.hour for s in slots], [9, 12, 15, 18, 21, 9, 12, 15])
        self.assertTrue(all(b - a >= timedelta(hours=3) for a, b in zip(slots, slots[1:])))

    def test_disabled_batches_and_flagged_videos_are_never_posted(self):
        with mock.patch('publishing.upload_batch') as upload:
            self.assertIsNone(autopost.after_render('b1', 'j1', True, notify=lambda _: None))
            autopost.enable('b1', made_for_kids=False, soundtrack_cleared=True)
            record = autopost.after_render('b1', 'j1', False, notify=lambda _: None)
        upload.assert_not_called()
        self.assertEqual(record['status'], 'held')

    def test_ready_video_is_approved_and_scheduled_public_on_youtube_only(self):
        autopost.enable('b1', made_for_kids=False, soundtrack_cleared=True, spacing_hours=3)
        with mock.patch('publishing.upload_batch') as upload, mock.patch('studio.review') as review:
            first = autopost.after_render('b1', 'j1', True, notify=lambda _: None)
            second = autopost.after_render('b1', 'j2', True, notify=lambda _: None)
            again = autopost.after_render('b1', 'j1', True, notify=lambda _: None)
        self.assertEqual(upload.call_count, 2)  # j1 is not uploaded twice
        self.assertEqual(again, first)
        review.assert_any_call('j1', 'approved')
        for call in upload.call_args_list:
            self.assertEqual(call.args[2], ('youtube',))
            self.assertIs(call.kwargs['lock'], False)
        options = upload.call_args_list[1].args[3]
        self.assertEqual(options.youtube_visibility, 'private')  # YouTube flips it public at publishAt
        self.assertIsNotNone(options.youtube_start)
        gap = datetime.fromisoformat(second['release']) - datetime.fromisoformat(first['release'])
        self.assertGreaterEqual(gap, timedelta(hours=3))

    def test_upload_failure_is_recorded_and_does_not_raise(self):
        autopost.enable('b1', made_for_kids=False, soundtrack_cleared=True)
        with mock.patch('publishing.upload_batch', side_effect=RuntimeError('quota exceeded')), \
                mock.patch('studio.review'):
            record = autopost.after_render('b1', 'j1', True, notify=lambda _: None)
        self.assertEqual(record['status'], 'failed')
        self.assertIn('quota', record['note'])
        self.assertEqual(autopost.load()['slots'], [])

    def test_audience_must_be_known(self):
        with self.assertRaises(ValueError):
            autopost.enable('b1', made_for_kids=None, soundtrack_cleared=True)


if __name__ == '__main__':
    unittest.main()
