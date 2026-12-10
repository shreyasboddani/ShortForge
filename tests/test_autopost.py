import tempfile
import unittest
from pathlib import Path
from unittest import mock

import autopost


class AutopostTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.state = mock.patch.object(autopost, 'STATE', Path(self.folder.name) / 'autopost.json')
        self.state.start()

    def tearDown(self):
        self.state.stop()
        self.folder.cleanup()

    def test_disabled_batches_and_flagged_videos_are_never_posted(self):
        with mock.patch('publishing.upload_batch') as upload:
            self.assertIsNone(autopost.after_render('b1', 'j1', True, notify=lambda _: None))
            autopost.enable('b1', made_for_kids=False, soundtrack_cleared=True)
            record = autopost.after_render('b1', 'j1', False, notify=lambda _: None)
        upload.assert_not_called()
        self.assertEqual(record['status'], 'held')

    def test_ready_video_is_approved_and_posted_public_on_youtube_only(self):
        autopost.enable('b1', made_for_kids=False, soundtrack_cleared=True)
        with mock.patch('publishing.upload_batch') as upload, mock.patch('studio.review') as review:
            first = autopost.after_render('b1', 'j1', True, notify=lambda _: None)
            autopost.after_render('b1', 'j2', True, notify=lambda _: None)
            again = autopost.after_render('b1', 'j1', True, notify=lambda _: None)
        self.assertEqual(upload.call_count, 2)  # j1 is not uploaded twice
        self.assertEqual(again, first)
        review.assert_any_call('j1', 'approved', lock=False)
        for call in upload.call_args_list:
            self.assertEqual(call.args[1:3], (call.args[1], ('youtube',)))
            self.assertIs(call.kwargs['lock'], False)
            options = call.args[3]
            self.assertEqual(options.youtube_visibility, 'public')
            self.assertIsNone(options.youtube_start)  # posted right away, not scheduled

    def test_upload_failure_is_recorded_and_does_not_raise(self):
        autopost.enable('b1', made_for_kids=False, soundtrack_cleared=True)
        with mock.patch('publishing.upload_batch', side_effect=RuntimeError('quota exceeded')), \
                mock.patch('studio.review'):
            record = autopost.after_render('b1', 'j1', True, notify=lambda _: None)
        self.assertEqual(record['status'], 'failed')
        self.assertIn('quota', record['note'])

    def test_only_real_defects_in_frame_notes_hold_a_video(self):
        from studio import serious_frame_notes
        noise = ['Shot 1: The character is visible, but the camera is at eye level rather than overhead as requested.',
                 'Shot 1: The character is visible, but the framing is a medium shot. No issues found.',
                 'Shot 20: The action of waving is not captured in the single frame.']
        real = ['Shot 1: Missing visible cast. The character is cropped out of the frame.',
                'Shot 2: The timer above his head is not visible.',
                'Rendered-frame review unavailable. timed out']
        self.assertEqual(serious_frame_notes(noise), [])
        self.assertEqual(serious_frame_notes(real), real)

    def test_posts_are_general_audience(self):
        autopost.enable('b1', soundtrack_cleared=True)
        with mock.patch('publishing.upload_batch') as upload, mock.patch('studio.review'):
            autopost.after_render('b1', 'j1', True, notify=lambda _: None)
        self.assertIs(upload.call_args.args[3].made_for_kids, False)
        with self.assertRaises(ValueError):
            autopost.enable('b2', made_for_kids=True, soundtrack_cleared=True)


if __name__ == '__main__':
    unittest.main()
