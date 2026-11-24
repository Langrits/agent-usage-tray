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

    def check(self, at, used, resets_at, credits=None, data_at=None, windows=None):
        """at: 조회한 시각, data_at: 자료의 기준 시각(작업 기록으로 대신하면 과거일 수 있다). credits=None: 개수 없음."""
        u = Usage(self.provider, "Codex", windows=windows or [Window("weekly", "주간", used, resets_at)],
                  reset_credits=None if credits is None else ResetCredits(credits),
                  data_at=at if data_at is None else data_at)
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
        # 0%인 동안 Codex 초기화 시각은 조회마다 뒤로 밀린다 (조회 간격이 30분·60분이면 한 번에 그만큼)
        for minutes in (30, 60):
            self.provider = f"test-drift-{minutes}"
            for i in range(6):
                at = T0 + i * minutes * 60
                self.check(at, 0, at + 7 * D)
            self.assertEqual(self.sent, [])
            self.assertIsNone(self.early())

    def test_mark_ends_with_its_cycle(self):
        self.check(T0, 40, T0 + 5 * D)
        self.check(T0 + 300, 0, T0 + 300 + 7 * D)
        self.check(T0 + 600, 5, T0 + 300 + 7 * D)
        self.assertIsNotNone(self.early())
        end = T0 + 300 + 7 * D
        self.check(end - 50, 30, end)              # 끝나기 50초 전에는 아직 표시한다
        self.assertIsNotNone(self.early())
        self.check(end + 60, 0, end + 60 + 7 * D)
        self.assertIsNone(self.early())

    def test_unknown_credit_count_waits_instead_of_confirming(self):
        # 재설정권 개수가 없는 조회(작업 기록으로 대신한 조회)는 '줄지 않았다'가 아니라 '모른다'
        self.check(T0, 70, T0 + 2 * D, credits=2)
        self.check(T0 + 300, 0, T0 + 300 + 7 * D, credits=2)
        self.check(T0 + 600, 0, T0 + 600 + 7 * D, credits=None)
        self.assertEqual(self.sent, [])
        self.assertIsNone(self.early())
        self.check(T0 + 900, 0, T0 + 900 + 7 * D, credits=1)   # 알고 보니 재설정권을 썼다
        self.assertEqual(self.titles(), [t("n_reset_title")])
        self.assertIsNone(self.early())

    def test_unknown_credit_count_then_unchanged_confirms(self):
        self.check(T0, 70, T0 + 2 * D, credits=2)
        self.check(T0 + 300, 0, T0 + 300 + 7 * D, credits=2)
        self.check(T0 + 600, 0, T0 + 600 + 7 * D, credits=None)
        self.check(T0 + 900, 0, T0 + 900 + 7 * D, credits=2)
        self.assertEqual(self.titles(), [t("n_early_title")])
        self.assertIsNotNone(self.early())

    def test_old_log_data_after_a_failed_request_is_ignored(self):
        # 10:00, 10:05 조회 성공 → 10:10 조회 실패로 10:00 작업 기록을 다시 읽음 → 10:15 조회 성공(재설정권 1개 줄어 있음)
        self.check(T0, 70, T0 + 2 * D, credits=2)
        self.check(T0 + 300, 0, T0 + 300 + 7 * D, credits=2)
        self.check(T0 + 600, 70, T0 + 2 * D, credits=None, data_at=T0)
        self.assertEqual(self.sent, [])
        self.check(T0 + 900, 0, T0 + 300 + 7 * D, credits=1)
        self.assertEqual(self.titles(), [t("n_reset_title")])   # 한 번만
        self.assertIsNone(self.early())

    def test_the_same_data_again_does_not_confirm(self):
        self.check(T0, 40, T0 + 5 * D)
        self.check(T0 + 300, 0, T0 + 300 + 7 * D)
        self.check(T0 + 600, 0, T0 + 300 + 7 * D, data_at=T0 + 300)   # 같은 기록을 다시 읽음
        self.assertEqual(self.sent, [])
        self.check(T0 + 900, 0, T0 + 900 + 7 * D)
        self.assertEqual(self.titles(), [t("n_early_title")])

    def test_old_data_does_not_move_the_credit_count_either(self):
        # 옛 자료에 재설정권 개수가 실려 와도 비교 기준을 바꾸지 않는다 (바꾸면 다음 조회에서 '줄지 않았다'가 된다)
        self.check(T0, 70, T0 + 2 * D, credits=2)
        self.check(T0 + 300, 0, T0 + 300 + 7 * D, credits=2)
        self.check(T0 + 600, 0, T0 + 300 + 7 * D, credits=1, data_at=T0 + 300)
        self.check(T0 + 900, 0, T0 + 900 + 7 * D, credits=1)
        self.assertEqual(self.titles(), [t("n_reset_title")])
        self.assertIsNone(self.early())

    def test_clock_set_back_does_not_freeze_the_alerts(self):
        self.check(T0, 70, T0 + 600)
        self.check(T0 - H, 90, T0 + 600)           # PC 시계가 1시간 뒤로 갔다
        self.assertEqual(self.titles(), [t("n_low_title")])
        self.check(T0 - H + 300, 91, T0 + 600)
        self.assertEqual(len(self.sent), 1)        # 그 뒤로는 평소처럼 (같은 주기라 부족 알림은 한 번)

    def test_records_expire_even_if_only_old_data_comes(self):
        self.check(T0, 40, T0 + 5 * D)
        self.check(T0 + 300, 0, T0 + 300 + 7 * D)
        self.check(T0 + 600, 0, T0 + 300 + 7 * D)
        self.assertIsNotNone(self.early())
        self.check(T0 + 8 * D, 0, T0 + 300 + 7 * D, data_at=T0 + 600)   # 새 자료 없이 옛 기록만 다시 읽힌다
        self.assertIsNone(self.early())

    def test_candidate_survives_a_restart(self):
        self.check(T0, 40, T0 + 5 * D)
        self.check(T0 + 300, 0, T0 + 300 + 7 * D)
        self.n = Notifier(self.settings, lambda title, msg: self.sent.append((title, msg)))   # 앱을 다시 켰다
        self.check(T0 + 4 * H, 0, T0 + 4 * H + 7 * D)
        self.assertEqual(self.titles(), [t("n_early_title")])

    def test_several_limits_reset_early_together(self):
        def both(at, used, five, week, credits):
            self.check(at, None, None, credits=credits, windows=[Window("five_hour", "5시간", used[0], five),
                                                                 Window("seven_day", "주간", used[1], week)])
        both(T0, (50, 40), T0 + 3 * H, T0 + 4 * D, 2)
        both(T0 + 300, (0, 0), None, T0 + 300 + 7 * D, 2)          # 5시간 한도는 쓰기 전까지 초기화 시각이 없다
        both(T0 + 600, (0, 0), None, T0 + 600 + 7 * D, 2)
        # 5시간 한도는 초기화 시각이 없어 이르다고 판단할 수 없으니 지금까지처럼 일반 초기화 알림, 주간은 이른 초기화
        self.assertEqual(self.titles(), [t("n_reset_title"), t("n_early_title")])
        self.assertIsNotNone(self.n.early_reset(self.provider, "seven_day"))
        both(T0 + 900, (10, 1), T0 + 900 + 5 * H, T0 + 600 + 7 * D, 2)
        later = T0 + 2 * H
        both(later, (0, 0), later + 5 * H, later + 7 * D, 1)                 # 재설정권을 쓰면 둘 다 빠진다
        both(later + 300, (0, 0), later + 300 + 5 * H, later + 300 + 7 * D, 1)
        self.assertEqual(self.titles(), [t("n_reset_title"), t("n_early_title")])     # 더 늘지 않는다
        self.assertIsNone(self.n.early_reset(self.provider, "five_hour"))
        self.assertIsNone(self.n.early_reset(self.provider, "seven_day"))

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
