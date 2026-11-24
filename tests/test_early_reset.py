"""예정보다 이른 초기화: 판단(재설정권 제외, 다음 조회에서 확정), 카드 설명 글자, 설명 창."""
import os
import sys
import tkinter as tk
import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _testdata  # noqa: E402,F401  실제 데이터 폴더를 쓰지 않도록 store 보다 먼저

from agent_usage import format as fmt  # noqa: E402
from agent_usage import i18n, notify  # noqa: E402
from agent_usage.app import early_tip  # noqa: E402
from agent_usage.i18n import t  # noqa: E402
from agent_usage.models import ResetCredits, Usage, Window  # noqa: E402
from agent_usage.notify import Notifier  # noqa: E402
from agent_usage.store import settings  # noqa: E402
from agent_usage.theme import LIGHT  # noqa: E402
from agent_usage.tooltip import Tip  # noqa: E402

H, D = 3600, 86400
T0 = 1_900_000_000.0


class EarlyResetTest(unittest.TestCase):
    def setUp(self):
        i18n.set_language("ko")
        self.sent = []
        self.settings = settings()
        self.n = Notifier(self.settings, lambda title, msg: self.sent.append((title, msg)))
        self.provider = "test-" + self._testMethodName       # 알림 상태 파일을 함께 쓰므로 시험마다 다른 이름

    def tearDown(self):
        i18n.set_language(None)

    def check(self, at, used, resets_at, credits=None):
        u = Usage(self.provider, "Codex", windows=[Window("weekly", "주간", used, resets_at)],
                  reset_credits=None if credits is None else ResetCredits(credits), data_at=at)
        with mock.patch.object(notify.time, "time", return_value=at):
            self.n.check(u)

    def titles(self):
        return [title for title, _ in self.sent]

    def early(self):
        return self.n.early_reset(self.provider, "weekly")

    def test_early_reset_is_confirmed_on_the_next_refresh(self):
        planned = T0 + 5 * D
        self.check(T0, 40, planned, credits=2)
        self.check(T0 + 300, 0, T0 + 300 + 7 * D, credits=2)
        self.assertEqual(self.sent, [])            # 재설정권이 한 조회 늦게 줄 수 있어 아직 알리지 않는다
        self.assertIsNone(self.early())
        self.check(T0 + 600, 0, T0 + 600 + 7 * D, credits=2)   # 쓰기 전까지 초기화 시각은 뒤로 밀린다
        self.assertEqual(self.titles(), [t("n_early_title")])
        self.assertIn(fmt.clock(planned), self.sent[0][1])
        e = self.early()
        self.assertEqual((e["after"], e["seen"], e["planned"]), (T0, T0 + 300, planned))
        self.check(T0 + 900, 1, T0 + 900 + 7 * D, credits=2)
        self.assertEqual(len(self.sent), 1)        # 한 번만
        self.assertIsNotNone(self.early())

    def test_small_early_reset_is_reported_too(self):
        # 10/20: 19%에서 전체 초기화. 예전에는 20%p 넘게 줄지 않아 아무 알림도 없었다
        self.check(T0, 19, T0 + 5 * D)
        self.check(T0 + 300, 0, T0 + 300 + 7 * D)
        self.check(T0 + 600, 0, T0 + 600 + 7 * D)
        self.assertEqual(self.titles(), [t("n_early_title")])

    def test_reset_credit_used_in_the_same_refresh_is_skipped(self):
        self.check(T0, 70, T0 + 2 * D, credits=2)       # 30% 남음: 부족 알림은 안 나온다
        self.check(T0 + 300, 0, T0 + 300 + 7 * D, credits=1)
        self.check(T0 + 600, 0, T0 + 600 + 7 * D, credits=1)
        self.assertEqual(self.titles(), [t("n_reset_title")])   # 지금까지처럼 일반 초기화 알림 한 번
        self.assertIsNone(self.early())

    def test_reset_credit_drop_seen_one_refresh_later_is_skipped(self):
        self.check(T0, 70, T0 + 2 * D, credits=2)       # 30% 남음: 부족 알림은 안 나온다
        self.check(T0 + 300, 0, T0 + 300 + 7 * D, credits=2)
        self.check(T0 + 600, 0, T0 + 600 + 7 * D, credits=1)
        self.assertEqual(self.titles(), [t("n_reset_title")])
        self.assertIsNone(self.early())

    def test_scheduled_reset_is_not_early(self):
        planned = T0 + 600
        self.check(T0, 40, planned)
        self.check(planned + 120, 0, planned + 120 + 7 * D)
        self.check(planned + 420, 0, planned + 420 + 7 * D)
        self.assertEqual(self.titles(), [t("n_reset_title")])
        self.assertIsNone(self.early())

    def test_reset_noticed_only_after_the_planned_time_is_not_early(self):
        # 앱이 꺼져 있는 동안 원래 예정 시각도 지났으면 일찍 초기화됐는지 알 수 없다
        self.check(T0, 40, T0 + 5 * D)
        self.check(T0 + 6 * D, 0, T0 + 13 * D)
        self.check(T0 + 6 * D + 300, 0, T0 + 13 * D + 300)
        self.assertNotIn(t("n_early_title"), self.titles())
        self.assertIsNone(self.early())

    def test_unused_window_drifting_later_is_not_a_reset(self):
        # 0%인 동안 Codex 초기화 시각은 조회마다 뒤로 밀린다 (30분 간격 조회면 한 번에 30분)
        for i in range(6):
            at = T0 + i * 30 * 60
            self.check(at, 0, at + 7 * D)
        self.assertEqual(self.sent, [])
        self.assertIsNone(self.early())

    def test_mark_ends_with_its_cycle(self):
        self.check(T0, 40, T0 + 5 * D)
        self.check(T0 + 300, 0, T0 + 300 + 7 * D)
        self.check(T0 + 600, 5, T0 + 300 + 7 * D)
        self.assertIsNotNone(self.early())
        end = T0 + 300 + 7 * D
        self.check(end + 60, 0, end + 60 + 7 * D)
        self.assertIsNone(self.early())

    def test_reset_alert_switch_off_still_marks_the_card(self):
        self.settings.data["notify_reset"] = False        # 이 시험 안에서만 (파일에 저장하지 않는다)
        self.check(T0, 40, T0 + 5 * D)
        self.check(T0 + 300, 0, T0 + 300 + 7 * D)
        self.check(T0 + 600, 0, T0 + 600 + 7 * D)
        self.assertEqual(self.sent, [])
        self.assertIsNotNone(self.early())

    def test_state_from_an_older_version_still_works(self):
        # 이전 버전의 알림 상태에는 직전 조회 시각("ts")이 없다
        self.n.state.data[f"{self.provider}:weekly"] = {"used": 40, "resets_at": T0 + 5 * D, "low_cycle": None}
        self.check(T0 + 300, 0, T0 + 300 + 7 * D)
        self.check(T0 + 600, 0, T0 + 600 + 7 * D)
        e = self.early()
        self.assertIsNone(e["after"])
        self.assertEqual(e["seen"], T0 + 300)


class EarlyTipTest(unittest.TestCase):
    def setUp(self):
        i18n.set_language("ko")

    def tearDown(self):
        i18n.set_language(None)

    def test_lists_when_it_reset_and_when_it_was_planned(self):
        title, body = early_tip({"after": T0 - 300, "seen": T0, "planned": T0 + 5 * D}, "weekly", False)
        self.assertEqual(title, "예정보다 일찍 초기화됨")
        self.assertEqual(body.splitlines(), ["• 초기화된 시각: " + fmt.clock(T0),
                                             "• 원래 예정: " + fmt.clock(T0 + 5 * D)])

    def test_shows_a_range_when_the_last_check_was_long_before(self):
        _, body = early_tip({"after": T0 - 7 * H, "seen": T0, "planned": T0 + 5 * D}, "weekly", False)
        a, b = fmt.clock_span(T0 - 7 * H, T0)
        self.assertEqual(body.splitlines()[0], "• 초기화된 시각: " + f"{a} ~ {b} 사이")

    def test_codex_explains_when_the_next_reset_comes(self):
        e = {"after": None, "seen": T0, "planned": T0 + 5 * D}
        self.assertEqual(early_tip(e, "weekly", True)[1].splitlines()[-1],
                         "• 다음 초기화: 초기화 후 처음 쓴 때부터 7일 뒤")
        self.assertEqual(len(early_tip(e, "month", True)[1].splitlines()), 2)    # 길이를 모르는 한도는 뺀다
        self.assertEqual(len(early_tip(e, "weekly", False)[1].splitlines()), 2)

    def test_clock_span_drops_the_date_on_the_same_day(self):
        a = datetime(2026, 11, 20, 2, 0).timestamp()
        self.assertEqual(fmt.clock_span(a, datetime(2026, 11, 20, 9, 35).timestamp()), (fmt.clock(a), "09:35"))
        b = datetime(2026, 11, 21, 9, 35).timestamp()
        self.assertEqual(fmt.clock_span(a, b), (fmt.clock(a), fmt.clock(b)))


class TipWindowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tk.Tk()
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def setUp(self):
        popup = SimpleNamespace(app=SimpleNamespace(pal=LIGHT, root=self.root), px=lambda v: int(v),
                                visible=False, win=None, _check_focus=lambda: None)
        self.host = tk.Toplevel(self.root)
        self.host.geometry("200x80+300+300")
        self.mark = tk.Label(self.host, text="i")
        self.mark.pack()
        self.host.update()
        self.tip = Tip(popup)
        self.tip.attach(self.mark, ("제목", "본문"))

    def tearDown(self):
        self.tip.destroy()
        self.host.destroy()

    def test_hover_shows_below_the_mark_and_leaving_hides(self):
        self.mark.event_generate("<Enter>")
        self.root.update()
        self.assertTrue(self.tip.shown)
        self.assertEqual(self.tip.title.cget("text"), "제목")
        self.assertGreater(self.tip.win.winfo_rooty(), self.mark.winfo_rooty())
        self.mark.event_generate("<Leave>")
        self.assertFalse(self.tip.shown)

    def test_click_pins_until_clicked_again(self):
        self.mark.event_generate("<Button-1>")
        self.mark.event_generate("<Leave>")
        self.assertTrue(self.tip.shown and self.tip.pinned)
        self.mark.event_generate("<Enter>")
        self.assertTrue(self.tip.pinned)           # 다시 올려도 고정은 그대로
        self.mark.event_generate("<Button-1>")
        self.assertFalse(self.tip.shown)

    def test_refresh_updates_the_open_text(self):
        self.tip.show(self.mark)
        self.mark.tip = ("새 제목", "새 본문")
        self.tip.refresh(self.mark)
        self.assertEqual((self.tip.title.cget("text"), self.tip.body.cget("text")), ("새 제목", "새 본문"))


if __name__ == "__main__":
    unittest.main()
