import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import media
import publishing
from publishing import META, YOUTUBE, YT_UPLOAD, ReleaseOptions
from story import Episode
import studio


def response(code=200, data=None, headers=None):
    reply = Mock(status_code=code, headers=headers or {})
    reply.json.return_value = data or {}
    return reply


class PublishingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        for module in (media, studio, publishing):
            setting = patch.object(module, 'HOME', self.home)
            setting.start()
            self.addCleanup(setting.stop)
        self.episode = Episode.model_validate(media.read_json(media.ROOT / 'episodes/the-morning-i-hid.json'))
        self.batch = studio.enqueue(manifests=(self.episode,))
        self.id = studio.jobs(self.batch)[0]['id']
        self.folder = studio.job_folder(self.id)
        (self.folder / 'episode.mp4').write_bytes(b'MP4 TEST BYTES')
        (self.folder / 'captions.srt').write_text('1\n00:00:00,000 --> 00:00:01,000\nScript\n')
        media.save_json(self.folder / 'qa.json', {'passed': True, 'width': 1080, 'height': 1920})
        studio.set_job(self.id, 'review', 'Ready')

    def test_copy_preview_and_approval_applies_to_the_current_edit(self):
        edited = {self.id: {'title': 'Edited title', 'youtube_description': 'Edited description', 'instagram_caption': 'Edited caption'}}
        path = publishing.prepare_batch(self.batch, [self.id], edited)
        self.assertEqual(json.loads(path.read_text())[0]['title'], 'Edited title')
        with self.assertRaisesRegex(ValueError, 'Approve'):
            publishing.release_item(self.id, ReleaseOptions())
        studio.review(self.id, 'approved')
        self.assertIn('#Shorts', publishing.release_item(self.id, ReleaseOptions())['youtube_description'])
        (self.folder / 'captions.srt').write_text('new edit')
        with self.assertRaisesRegex(ValueError, 'Approve'):
            publishing.release_item(self.id, ReleaseOptions())

    def test_preview_and_music_gate(self):
        studio.review(self.id, 'approved')
        media.save_json(self.folder / 'qa.json', {'passed': True, 'width': 432, 'height': 768})
        with self.assertRaisesRegex(ValueError, 'full-resolution'):
            publishing.release_item(self.id, ReleaseOptions())
        media.save_json(self.folder / 'qa.json', {'passed': True, 'width': 1080, 'height': 1920, 'soundtrack': {'asset': 'user.mp3'}})
        with self.assertRaisesRegex(ValueError, 'rights'):
            publishing.release_item(self.id, ReleaseOptions())
        self.assertTrue(publishing.release_item(self.id, ReleaseOptions(soundtrack_cleared=True))['qa']['passed'])
        settings = self.home / 'music/background.json'
        settings.parent.mkdir()
        media.save_json(settings, {'sha256': 'current-track'})
        with self.assertRaisesRegex(ValueError, 'background MP3'):
            publishing.release_item(self.id, ReleaseOptions(soundtrack_cleared=True))

    def test_brand_watermark_is_required_when_art_is_configured(self):
        studio.review(self.id, 'approved')
        brand = {'name': 'Plot Misprint', 'sha256': 'configured-logo'}
        with patch.object(publishing, 'channel_brand', return_value=brand):
            with self.assertRaisesRegex(ValueError, 'watermark'):
                publishing.release_item(self.id, ReleaseOptions())
            media.save_json(self.folder / 'qa.json', {'passed': True, 'width': 1080, 'height': 1920,
                                                     'watermark': {'sha256': 'configured-logo'}})
            item = publishing.release_item(self.id, ReleaseOptions())
            self.assertIn('#PlotMisprint', item['instagram_caption'])

    def test_youtube_uploads_privately_then_attaches_srt_then_changes_visibility(self):
        session = Mock()
        url = f'{YT_UPLOAD}/videos?upload_id=test'
        session.request.side_effect = [
            response(headers={'Location': url}), response(308), response(201, {'id': 'test-video'}),
            response(data={'items': []}), response(data={'id': 'test-caption'}), response(),
        ]
        state = {'account': 'test-channel'}
        item = publishing.release_item(self.id)
        with patch.object(publishing, 'load_secret', return_value=None), patch.object(publishing, 'store_secret') as store:
            publishing.publish_youtube(session, 'mock', item, ReleaseOptions(False, 'public'), state,
                                      lambda **changes: state.update(changes), media.Limits(2))
        calls = session.request.call_args_list
        self.assertEqual(calls[0].kwargs['json']['status']['privacyStatus'], 'private')
        self.assertEqual(calls[1].kwargs['headers']['Content-Range'], 'bytes */14')
        self.assertIn(b'Script', calls[4].kwargs['data'])
        self.assertEqual(calls[5].args, ('PUT', f'{YOUTUBE}/videos'))
        self.assertEqual(calls[5].kwargs['json']['status']['privacyStatus'], 'public')
        self.assertEqual(state['caption_id'], 'test-caption')
        store.assert_called_once()

    def test_youtube_sign_in_reports_disabled_api_in_the_oauth_project(self):
        session = Mock()
        session.request.return_value = response(403, {'error': {
            'errors': [{'reason': 'accessNotConfigured'}],
            'details': [{'reason': 'SERVICE_DISABLED'}],
            'message': 'Do not expose raw provider responses',
        }})
        with self.assertRaisesRegex(RuntimeError, 'Enable YouTube Data API v3 in Google Cloud project sample-project') as failure:
            publishing.youtube_account(session, 'test-token', 'sample-project')
        self.assertNotIn('raw provider responses', str(failure.exception))

    def test_youtube_sign_in_distinguishes_missing_permission_and_missing_channel(self):
        session = Mock()
        session.request.side_effect = [
            response(403, {'error': {'details': [{'reason': 'ACCESS_TOKEN_SCOPE_INSUFFICIENT'}]}}),
            response(data={'items': []}),
        ]
        with self.assertRaisesRegex(RuntimeError, 'allow the YouTube permission'):
            publishing.youtube_account(session, 'test-token')
        with self.assertRaisesRegex(ValueError, 'returned no YouTube channel'):
            publishing.youtube_account(session, 'test-token')

    def test_youtube_keeps_oauth_client_for_retry_without_recording_unverified_channel(self):
        settings = {'project_id': 'sample-project', 'client_id': 'test.apps.googleusercontent.com',
                    'auth_uri': 'https://accounts.google.com/o/oauth2/auth',
                    'token_uri': 'https://oauth2.googleapis.com/token'}
        client = self.home / 'client.json'
        media.save_json(client, {'installed': settings})
        with patch('google_auth_oauthlib.flow.InstalledAppFlow.from_client_config') as flow, \
                patch.object(publishing, 'session_for_platform'), patch.object(publishing, 'store_secret') as store, \
                patch.object(publishing, 'youtube_account', side_effect=RuntimeError('API disabled')) as lookup:
            with self.assertRaisesRegex(RuntimeError, 'API disabled'):
                publishing.connect('youtube', credentials_file=client)
        store.assert_called_once_with(publishing.YOUTUBE_CLIENT, json.dumps(settings))
        self.assertEqual(lookup.call_args.args[-1], 'sample-project')
        self.assertFalse(publishing.account_file('youtube').exists())

    def test_instagram_uses_local_upload_and_waits_for_ready_container(self):
        session = Mock()
        session.request.side_effect = [
            response(data={'id': '123456'}), response(data={'success': True}),
            response(data={'status_code': 'FINISHED'}), response(data={'id': '777777'}),
        ]
        state = {'account': '888888'}
        item = publishing.release_item(self.id)
        with patch.object(publishing, 'instagram_upload_file', return_value=item['media']):
            publishing.publish_instagram(session, 'mock', item, state, lambda **changes: state.update(changes), media.Limits(2))
        calls = session.request.call_args_list
        self.assertEqual(calls[0].kwargs['data']['media_type'], 'REELS')
        self.assertEqual(calls[0].kwargs['data']['upload_type'], 'resumable')
        self.assertEqual(calls[0].kwargs['data']['caption'], item['instagram_caption'])
        self.assertEqual(calls[1].args[1], 'https://rupload.facebook.com/ig-api-upload/v27.0/123456')
        self.assertEqual(calls[1].kwargs['headers']['offset'], '0')
        self.assertEqual(calls[3].args, ('POST', f'{META}/888888/media_publish'))
        self.assertEqual(state['remote_id'], '777777')

    def test_instagram_reencode_replaces_old_muxer_cache_without_edit_lists(self):
        item = publishing.release_item(self.id)
        legacy = self.folder / 'instagram-upload.mp4'
        legacy.write_bytes(b'Legacy encoding')

        def encode(args, limits):
            args[-1].write_bytes(b'Current encoding')

        with patch.object(publishing, 'tool', return_value='ffmpeg'), \
                patch.object(publishing, 'command', side_effect=encode) as command:
            output = publishing.instagram_upload_file(item, media.Limits(2))
            self.assertEqual(output, publishing.instagram_upload_file(item, media.Limits(2)))
        command.assert_called_once()
        flags = command.call_args.args[0]
        self.assertEqual(flags[flags.index('-use_editlist') + 1], '0')
        self.assertEqual(output.read_bytes(), b'Current encoding')

    def test_instagram_checks_the_same_container_after_a_transfer_error(self):
        session = Mock()
        session.request.side_effect = [
            response(data={'id': '123456'}),
            response(400, {'debug_info': {'type': 'ProcessingFailedError'}}),
            response(data={'status_code': 'FINISHED'}), response(data={'id': '777777'}),
        ]
        state = {'account': '888888'}
        item = publishing.release_item(self.id)
        with patch.object(publishing, 'instagram_upload_file', return_value=item['media']):
            publishing.publish_instagram(session, 'mock', item, state, state.update, media.Limits(2))
        self.assertEqual(session.request.call_args_list[2].args, ('GET', f'{META}/123456'))
        self.assertEqual(session.request.call_args_list[3].kwargs['data'], {'creation_id': '123456'})
        self.assertFalse(state['transfer_rejected'])
        self.assertEqual(state['remote_id'], '777777')

    def test_instagram_reuses_only_valid_upload_addresses_after_a_failed_container(self):
        session = Mock()
        uri = 'https://rupload.facebook.com/ig-api-upload/123456'
        session.request.side_effect = [response(data={'status_code': 'EXPIRED'}),
                                       response(data={'id': '123456', 'uri': uri}),
                                       response(data={'success': True}), response(data={'status_code': 'FINISHED'}),
                                       response(data={'id': '777777'})]
        state = {'account': '888888', 'container': '111111', 'file_submitted': True}
        item = publishing.release_item(self.id)
        with patch.object(publishing, 'instagram_upload_file', return_value=item['media']):
            publishing.publish_instagram(session, 'mock', item, state,
                                         lambda **changes: state.update(changes), media.Limits(2))
        self.assertEqual(session.request.call_args_list[2].args[1], uri)
        self.assertEqual(state['remote_id'], '777777')

    def test_verified_music_credit_is_restored_to_edited_post_copy(self):
        item = {'youtube_description': 'Description', 'instagram_caption': 'Caption'}
        track = {'attribution': 'Music by the artist, CC BY 4.0'}
        publishing.add_soundtrack_credit(item, track)
        publishing.add_soundtrack_credit(item, track)
        self.assertEqual(item['youtube_description'].count(track['attribution']), 1)
        self.assertTrue(item['instagram_caption'].endswith(track['attribution']))

    def test_meta_authorization_finds_linked_profiles_through_page_access(self):
        graph = Mock()
        graph.__enter__ = Mock(return_value=graph)
        graph.__exit__ = Mock(return_value=False)
        graph.request.side_effect = [response(400), response(data={'data': [
            {'access_token': 'first-page', 'instagram_business_account': {'id': '11111', 'username': 'first'}},
            {'access_token': 'no-linked-profile'},
            {'access_token': 'second-page', 'instagram_business_account': {'id': '22222', 'username': 'second'}},
        ]})]
        with patch.object(publishing, 'session_for_platform', return_value=graph), \
                patch.object(publishing, 'meta_app', return_value=None):
            profiles = publishing.instagram_profiles('viewer-token')
        self.assertEqual([item['name'] for item in profiles], ['@first', '@second'])
        self.assertEqual(profiles[0]['page_token'], 'first-page')

    def test_a_pasted_explorer_token_is_made_long_lived_first(self):
        graph = Mock()
        graph.__enter__ = Mock(return_value=graph)
        graph.__exit__ = Mock(return_value=False)
        graph.get.return_value = response(data={'access_token': 'long-user'})
        graph.request.side_effect = [response(400), response(data={'data': [
            {'access_token': 'forever-page', 'instagram_business_account': {'id': '11111', 'username': 'first'}}]})]
        with patch.object(publishing, 'session_for_platform', return_value=graph), \
                patch.object(publishing, 'meta_app', return_value={'id': '123456', 'secret': 'abc'}):
            profiles = publishing.instagram_profiles('short-user')
        self.assertEqual(graph.get.call_args.kwargs['params']['fb_exchange_token'], 'short-user')
        self.assertEqual(graph.request.call_args_list[0].kwargs['headers']['Authorization'], 'Bearer long-user')
        self.assertEqual(profiles[0]['page_token'], 'forever-page')
        with self.assertRaises(ValueError):
            publishing.save_meta_app('my app', 'secret')
        self.assertEqual(publishing.describe_expiry(0), ' Its authorization does not expire.')

    def test_youtube_schedules_a_private_release_after_cover_is_ready(self):
        session = Mock()
        session.request.side_effect = [
            response(data={'items': [{'processingDetails': {'processingStatus': 'succeeded'}}]}),
            response(), response(),
        ]
        first_shot = self.folder / 'shot-01'
        first_shot.mkdir()
        (first_shot / 'frame-0001.jpg').write_bytes(b'cover bytes')
        item = publishing.release_item(self.id)
        item['youtube_publish_at'] = '2099-12-03T12:30:00+00:00'
        state = {'account': 'mock-id', 'remote_id': 'test-video', 'caption_id': 'test-captions'}
        publishing.publish_youtube(session, 'mock', item, ReleaseOptions(False, youtube_cover=True), state,
                                  lambda **changes: state.update(changes), media.Limits(2))
        calls = session.request.call_args_list
        self.assertEqual(calls[0].kwargs['params']['part'], 'processingDetails')
        self.assertEqual(calls[1].args[1], f'{YT_UPLOAD}/thumbnails/set')
        self.assertEqual(calls[1].kwargs['data'], b'cover bytes')
        self.assertEqual(calls[2].kwargs['json']['status']['privacyStatus'], 'private')
        self.assertEqual(calls[2].kwargs['json']['status']['publishAt'], item['youtube_publish_at'])

    def test_completed_remote_receipt_prevents_duplicate_publication(self):
        studio.review(self.id, 'approved')
        def deliver(session, token, item, state, persist, limits):
            persist(stage='Complete', remote_id='123456', visibility='published')
        with patch.object(publishing, 'connected_accounts', return_value={'instagram': {'id': '555555'}}), \
                patch.object(publishing, 'load_secret', return_value='mock'), \
                patch.object(publishing, 'session_for_platform'), \
                patch.object(publishing, 'publish_instagram', side_effect=deliver) as mock:
            self.assertEqual(publishing.upload_batch(self.batch, [self.id], ['instagram'], ReleaseOptions()), 1)
            self.assertEqual(publishing.upload_batch(self.batch, [self.id], ['instagram'], ReleaseOptions()), 1)
        self.assertEqual(mock.call_count, 1)

    def test_batch_delivers_five_to_each_platform_with_edited_copy(self):
        batch = studio.enqueue(manifests=tuple(
            self.episode.model_copy(update={'title': f'Local release {i}'}) for i in range(1, 6)
        ))
        chosen = {}
        for row in studio.jobs(batch):
            id_ = row['id']
            folder = studio.job_folder(id_)
            (folder / 'episode.mp4').write_bytes(b'MP4 TEST BYTES')
            (folder / 'captions.srt').write_text('Test captions')
            media.save_json(folder / 'qa.json', {'passed': True, 'width': 1080, 'height': 1920})
            studio.set_job(id_, 'review', 'Ready')
            studio.review(id_, 'approved')
            chosen[id_] = {'title': row['title'], 'youtube_description': f'YouTube text for {id_}',
                           'instagram_caption': f'Instagram text for {id_}'}
        accounts = {'youtube': {'id': 'channel'}, 'instagram': {'id': 'instagram'}}
        delivered = []

        def youtube(session, token, item, options, state, persist, limits):
            delivered.append((item['id'], 'youtube', item['youtube_description']))
            persist(stage='Complete', remote_id='youtube-video', visibility='private')

        def instagram(session, token, item, state, persist, limits):
            delivered.append((item['id'], 'instagram', item['instagram_caption']))
            persist(stage='Complete', remote_id='instagram-reel', visibility='published')

        with patch.object(publishing, 'connected_accounts', return_value=accounts), \
                patch.object(publishing, 'load_secret', return_value='mock'), \
                patch.object(publishing, 'session_for_platform'), \
                patch.object(publishing, 'youtube_token', return_value='mock'), \
                patch.object(publishing, 'youtube_account', return_value=accounts['youtube']), \
                patch.object(publishing, 'publish_youtube', side_effect=youtube), \
                patch.object(publishing, 'publish_instagram', side_effect=instagram):
            for _ in range(2):
                self.assertEqual(publishing.upload_batch(batch, chosen, accounts, ReleaseOptions(False), chosen), 10)

        expected = [(id_, platform, copy[field]) for id_, copy in chosen.items()
                    for platform, field in (('youtube', 'youtube_description'), ('instagram', 'instagram_caption'))]
        self.assertEqual(delivered, expected)

    def test_tiktok_initializes_uploads_chunks_and_polls_completion(self):
        session = Mock()
        session.request.side_effect = [
            response(data={'data': {'privacy_level_options': ['SELF_ONLY', 'PUBLIC_TO_EVERYONE'],
                                    'comment_disabled': False, 'duet_disabled': False, 'stitch_disabled': False},
                           'error': {'code': 'ok'}}),
            response(data={'data': {'publish_id': 'v_pub_url~v2.123456',
                                    'upload_url': 'https://open-upload.tiktokapis.com/upload/abc'},
                           'error': {'code': 'ok'}}),
            response(data={'data': {'status': 'PUBLISH_COMPLETE', 'publicaly_available_post_id': ['999888777']},
                           'error': {'code': 'ok'}}),
        ]
        session.put.return_value = response(201)
        state = {'account': 'tt-open-id'}
        item = publishing.release_item(self.id)
        publishing.publish_tiktok(session, 'tt-token', item, ReleaseOptions(False, tiktok_privacy='SELF_ONLY'),
                                  state, lambda **changes: state.update(changes), media.Limits(2))
        self.assertEqual(state['remote_id'], 'v_pub_url~v2.123456')
        self.assertEqual(state['stage'], 'Complete')
        self.assertEqual(state['post_ids'], ['999888777'])
        session.put.assert_called_once()
        self.assertEqual(session.put.call_args.kwargs['headers']['Content-Range'], 'bytes 0-13/14')

    def test_tiktok_upload_address_accepts_only_tiktok_hosts(self):
        for url in ('https://open-upload.tiktokapis.com/upload/abc', 'https://open-upload.tiktokapis.us/upload/abc'):
            publishing.validate_tiktok_upload(url)
        for url in ('http://open-upload.tiktokapis.us/upload/abc', 'https://tiktokapis.us.example.com/upload',
                    'https://example.com/open-upload.tiktokapis.com'):
            with self.assertRaises(RuntimeError):
                publishing.validate_tiktok_upload(url)

    def test_tiktok_connect_and_upload_batch_respect_duplicate_prevention(self):
        studio.review(self.id, 'approved')
        with patch.object(publishing, 'tiktok_app', return_value={'client_key': 'tt_client_123', 'client_secret': ''}), \
                patch.object(publishing, 'tiktok_oauth_code', return_value=('auth_code', 'http://127.0.0.1:9999/callback/', 'verifier')), \
                patch.object(publishing, 'session_for_platform') as session_ctx, \
                patch.object(publishing, 'store_secret') as store:
            session = session_ctx.return_value.__enter__.return_value
            session.request.side_effect = [
                response(data={'access_token': 'acc_1', 'refresh_token': 'ref_1', 'expires_in': 86400}),
                response(data={'data': {'user': {'open_id': 'tt_user_12345', 'display_name': 'Plot Misprint'}}, 'error': {'code': 'ok'}}),
            ]
            identity = publishing.connect('tiktok')
        self.assertEqual(identity, {'id': 'tt_user_12345', 'name': 'Plot Misprint'})
        # Only user.info.basic fields: asking for username without user.info.profile fails with a 401.
        self.assertEqual(session.request.call_args_list[1].kwargs['params'], {'fields': 'open_id,display_name'})
        store.assert_called_once()

        def deliver(session, token, item, options, state, persist, limits):
            persist(stage='Complete', remote_id='v_pub_url~v2.123456', visibility=options.tiktok_privacy)

        with patch.object(publishing, 'connected_accounts', return_value={'tiktok': identity}), \
                patch.object(publishing, 'load_secret', return_value=json.dumps({
                    'client_key': 'tt_client_123', 'access_token': 'acc_1',
                    'refresh_token': 'ref_1', 'expires_at': 9999999999})), \
                patch.object(publishing, 'session_for_platform'), \
                patch.object(publishing, 'tiktok_account', return_value=identity), \
                patch.object(publishing, 'publish_tiktok', side_effect=deliver) as mock:
            self.assertEqual(publishing.upload_batch(self.batch, [self.id], ['tiktok'], ReleaseOptions()), 1)
            self.assertEqual(publishing.upload_batch(self.batch, [self.id], ['tiktok'], ReleaseOptions()), 1)
        self.assertEqual(mock.call_count, 1)
