import os
import time
import tempfile
from pathlib import Path
from unittest import TestCase, mock

os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import desktop as d
import anime_universe as u


class AnimePage(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=d.QApplication.instance() or d.QApplication([])
        cls.app.setStyleSheet(d.STYLE)

    def test_speed(self):
        rows=(u.index_rows()*13)[:127]
        model=d.UniverseList(rows,[])
        start=time.perf_counter()
        model.filter('grimoire','','',False)
        self.assertLess(time.perf_counter()-start,.05)
        self.assertTrue(model.rows)

    def test_window(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(d.StudioWindow,'refresh_connections'), \
                mock.patch.object(d.StudioWindow,'refresh_models'),mock.patch.object(d.StudioWindow,'check_health'), \
                mock.patch.object(d.StudioWindow,'_load_pending_cloud',return_value=[]), \
                mock.patch.object(d,'QSettings',return_value=d.QSettings(tmp+'/test.ini',d.QSettings.IniFormat)), \
                mock.patch.object(d,'connected_accounts',return_value={}), mock.patch.object(d,'load_secret',return_value=None):
            win=d.StudioWindow()
            win.timer.stop()
            win.show()
            win.go(6)
            self.assertEqual(win.pages.currentIndex(),6)
            win.go(5)
            self.assertEqual(win.pages.currentIndex(),win.pages.count()-1)
            self.assertTrue(win.anime_view.isHidden() or not win.anime_view.isVisible())
            self.assertEqual(win.anime_builder(),dict(count=5,seconds=120,avoid=True))
            import anime_cloud as ac
            from copy import deepcopy
            stories=deepcopy(ac.GOLD['stories'])
            stories.append(deepcopy(stories[0]))
            stories[1]['anime']['universe_id']='naruto'
            reply=Path(tmp)/'multi.json'
            reply.write_text(ac.compact(dict(contract='anime-batch-1',stories=stories)),encoding='utf8')
            with mock.patch.object(d.QFileDialog,'getOpenFileNames',return_value=([str(reply)],'')):
                win.anime_open()
            self.assertIn('2 stories · 2 worlds',win.anime_quick_title.text())
            self.assertFalse(win.anime_auto.isEnabled())
            self.assertFalse(win.anime_draft_auto.isHidden())
            self.assertFalse(win.anime_draft_auto.isChecked())
            win.anime_draft_auto.click()
            self.assertTrue(win.anime_draft_auto.isChecked())
            win.anime_raw.clear()
            self.assertFalse(win.anime_draft_auto.isChecked())
            if folder:=os.environ.get('SF_ANIME_SCREENSHOTS'):
                win.resize(1280,800)
                self.app.processEvents()
                win.grab().save(str(Path(folder)/'quick.png'))
            win.anime_advanced.setChecked(True)
            for uid in ('black_clover','demon_slayer','naruto'):
                win.settings.setValue('anime/universe',uid)
                win.anime_filter()
                win.anime_copy('batch')
                packet=u.universe_packet(u.load_profile(uid))
                self.assertIn(packet,d.QApplication.clipboard().text())
                self.assertEqual(packet,win.anime_tabs.widget(4).toPlainText())
                for w,h in ((1280,800),(1920,1080)):
                    win.resize(w,h)
                    self.app.processEvents()
                    cards=[win.anime_columns.itemAt(i).widget().geometry() for i in range(3)]
                    self.assertTrue(all(a.right()<b.left() for a,b in zip(cards,cards[1:])))
                    if folder:=os.environ.get('SF_ANIME_SCREENSHOTS'):
                        self.assertTrue(win.grab().save(str(Path(folder)/f'{uid}-{w}.png')))
            win.hide()
            win.deleteLater()
            self.app.processEvents()

