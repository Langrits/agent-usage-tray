"""재설정권 만료 알림(3일 전·24시간 전)과 카드의 소멸 시각 경고 표시."""
import os
import sys
import time
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _testdata  # noqa: E402,F401  실제 데이터 폴더를 쓰지 않도록 store 보다 먼저

from agent_usage import format as fmt  # noqa: E402
from agent_usage import i18n, notify  # noqa: E402
from agent_usage.i18n import t  # noqa: E402
from agent_usage.models import ResetCredits, Usage  # noqa: E402
from agent_usage.notify import Notifier  # noqa: E402
from agent_usage.store import settings  # noqa: E402

H, D = 3600, 86400
T0 = 1_900_000_000.0
END = T0 + 10 * D


class CreditExpiryAlertTest(unittest.TestCase):
    def setUp(self):
        i18n.set_language("ko")
        self.sent = []
        self.settings = settings()
        self.settings["notify_reset"] = True
        self.n = self.notifier()
        self.provider = "test-" + self._testMethodName       # 알림 상태 파일을 함께 쓰므로 시험마다 다른 이름

    def tearDown(self):
        self.settings["notify_reset"] = True
        i18n.set_language(None)

    def notifier(self):
        return Notifier(self.settings, lambda title, msg: self.sent.append((title, msg)))

    def check(self, at, kinds=None, count=None, expires_at=None, title="Claude"):
        """at: 조회한 시각. kinds: [(종류, 개수, 만료)] 또는 None(종류 없이 count·expires_at만, Codex 방식)."""
        if kinds is not None:
            ends = [e for _, _, e in kinds if e]
            rc = ResetCredits(sum(n for _, n, _ in kinds), min(ends) if ends else None, list(kinds))
        else:
            rc = ResetCredits(count, expires_at)
        with mock.patch.object(notify.time, "time", return_value=at):
            self.n.check(Usage(self.provider, title, reset_credits=rc, data_at=at))

    def expiry(self):
        return [msg for title, msg in self.sent if title == t("n_rc_exp_title")]

    def state(self):
        return self.n.state[f"{self.provider}:rc_expiry"]

    def test_alerts_three_days_before_and_a_day_before(self):
        full = [("전체", 1, END)]
        self.check(END - 5 * D, full)
        self.assertEqual(self.expiry(), [])                    # 3일보다 많이 남았다
        self.check(END - 3 * D, full)                          # 경계: 딱 3일 전
        self.assertEqual(len(self.expiry()), 1)
        self.assertIn("Claude 전체 재설정권 1장", self.expiry()[0])
        self.assertIn(fmt.clock_near(END), self.expiry()[0])
        self.check(END - 2 * D, full)
        self.check(END - 24 * H - 60, full)
        self.assertEqual(len(self.expiry()), 1)                # 같은 단계는 한 번만
        self.check(END - 24 * H, full)                         # 경계: 딱 24시간 전
        self.assertEqual(len(self.expiry()), 2)
        self.check(END - 2 * H, full)
        self.check(END - 60, full)
        self.assertEqual(len(self.expiry()), 2)

    def test_only_the_nearest_stage_after_the_app_was_off(self):
        self.check(END - 10 * H, [("전체", 1, END)])            # 처음 본 것이 이미 두 시점을 모두 지났다
        self.check(END - 9 * H, [("전체", 1, END)])
        self.assertEqual(len(self.expiry()), 1)

    def test_no_repeat_when_the_expiry_time_jitters_or_the_app_restarts(self):
        self.check(END - 2 * D, [("전체", 1, END)])
        self.check(END - 2 * D + 300, [("전체", 1, END + 1)])   # 서버가 준 시각이 조금 흔들린다
        self.check(END - 2 * D + 600, [("전체", 1, END - 1)])
        self.n = self.notifier()                               # 앱을 다시 켰다
        self.check(END - 2 * D + 900, [("전체", 1, END)])
        self.assertEqual(len(self.expiry()), 1)

    def test_a_new_credit_is_announced_again(self):
        self.check(END - 10 * H, [("전체", 1, END)])
        later = END + 30 * D
        self.check(END + H, [("전체", 1, later)])               # 다음 달 재설정권: 아직 멀다
        self.assertEqual(len(self.expiry()), 1)
        self.check(later - 2 * D, [("전체", 1, later)])
        self.check(later - 5 * H, [("전체", 1, later)])
        self.assertEqual(len(self.expiry()), 3)

    def test_each_kind_is_tracked_on_its_own(self):
        kinds = [("전체", 1, END), ("Fable", 2, END + 2 * D)]
        self.check(END - 2 * D, kinds)
        self.assertEqual(len(self.expiry()), 1)                # Fable은 4일 남았다
        self.assertIn("전체", self.expiry()[0])
        self.check(END - 12 * H, kinds)                        # 전체 24시간 전 + Fable 3일 전
        self.assertEqual(len(self.expiry()), 3)
        self.assertIn("Fable 재설정권 2장 중 가장 이른 것", self.expiry()[2])
        # 만료 시각이 같아도 종류가 다르면 따로 알린다
        self.provider += "-same-end"
        self.check(END - 2 * D, [("전체", 1, END), ("Fable", 1, END)])
        self.assertEqual(len(self.expiry()), 5)

    def test_records_are_dropped_after_the_expiry(self):
        self.check(END - 10 * H, [("전체", 1, END)])
        self.assertEqual([r["stage"] for r in self.state()], ["h24"])
        self.check(END + 60, [])                               # 쓰지 않은 채 만료돼 목록에서 빠졌다
        self.assertIsNone(self.state())
        self.assertEqual(len(self.expiry()), 1)

    def test_follows_the_reset_alert_switch(self):
        self.settings["notify_reset"] = False
        self.check(END - 2 * D, [("전체", 1, END)])
        self.check(END - 10 * H, [("전체", 1, END)])
        self.assertEqual(self.sent, [])
        self.settings["notify_reset"] = True                   # 나중에 켜면 그때의 가장 가까운 단계를 한 번
        self.check(END - 9 * H, [("전체", 1, END)])
        self.check(END - 8 * H, [("전체", 1, END)])
        self.assertEqual(len(self.expiry()), 1)

    def test_nothing_without_an_expiry_time_or_without_credits(self):
        self.check(T0, [("전체", 1, None)])
        self.check(T0 + 300, count=2, expires_at=None, title="Codex")
        self.check(T0 + 600, count=0, expires_at=T0 + H, title="Codex")
        self.check(T0 + 900, [("전체", 0, T0 + 2 * H)])
        self.check(T0 + 1200, [("전체", 1, T0 + 600)])          # 이미 지난 만료 시각
        self.assertEqual(self.expiry(), [])
        self.assertIsNone(self.state())

    def test_codex_style_count_without_kinds(self):
        self.check(END - 2 * D, count=1, expires_at=END, title="Codex")
        self.assertEqual(self.expiry(), [t("n_rc_exp_one", name="Codex", when=fmt.clock_near(END))])
        self.check(END - 10 * H, count=3, expires_at=END, title="Codex")
        self.assertEqual(self.expiry()[1], t("n_rc_exp_many", name="Codex", n=3, when=fmt.clock_near(END)))

    def test_where_to_use_it_is_added_only_for_known_services(self):
        with mock.patch.dict(notify.EXPIRY_WHERE, {self.provider: "n_rc_exp_where_claude"}):
            self.check(END - 2 * D, [("전체", 1, END)])
        self.assertTrue(self.expiry()[0].endswith(t("n_rc_exp_where_claude")))
        self.assertEqual(notify.EXPIRY_WHERE.get("claude"), "n_rc_exp_where_claude")
        self.assertNotIn("codex", notify.EXPIRY_WHERE)

    def test_arrival_alert_still_works_next_to_it(self):
        self.check(END - 10 * D, count=0, title="Codex")
        self.check(END - 2 * D, count=1, expires_at=END, title="Codex")     # 새로 생겼는데 벌써 3일 안
        self.assertEqual([title for title, _ in self.sent], [t("n_rc_title"), t("n_rc_exp_title")])

    def check_rc(self, at, rc, title="Claude"):
        with mock.patch.object(notify.time, "time", return_value=at):
            self.n.check(Usage(self.provider, title, reset_credits=rc, data_at=at))

    def test_two_credits_of_one_kind_each_get_both_stages(self):
        # Codex 검토 지적 1: 종류별 가장 이른 시각만 보면 둘째 장의 3일 전 알림이 빠진다
        from agent_usage.providers import claude
        iso = lambda ts: datetime.fromtimestamp(ts, timezone.utc).isoformat()
        first, second = END, END + 12 * H
        ce = {"eligible": True, "grants": [
            {"resets_left": 1, "ends_at": iso(first), "clears": ["five_hour", "seven_day"]},
            {"resets_left": 1, "ends_at": iso(second), "clears": ["five_hour", "seven_day"]},
            {"resets_left": 2, "ends_at": iso(second), "clears": ["five_hour", "seven_day"]}]}

        def at(now):
            with mock.patch.object(claude.time, "time", return_value=now):
                rc = claude._reset_credits(ce)
            self.check_rc(now, rc)

        at(first - 2 * D)
        self.assertEqual(self.expiry(), [
            t("n_rc_exp_one", name="Claude 전체", when=fmt.clock_near(first)),
            t("n_rc_exp_n", name="Claude 전체", n=3, when=fmt.clock_near(second))])
        at(first - 20 * H)                       # 첫 장만 24시간 안
        self.assertEqual(len(self.expiry()), 3)
        at(first + H)                            # 첫 장은 만료됐고 둘째 묶음은 11시간 남았다
        self.assertEqual(len(self.expiry()), 4)
        at(first + 2 * H)
        self.assertEqual(len(self.expiry()), 4)

    def test_codex_details_give_each_expiry(self):
        from agent_usage.providers import codex
        iso = lambda ts: datetime.fromtimestamp(ts, timezone.utc).isoformat()
        now = time.time()
        d = {"credits": [{"status": "available", "expires_at": iso(now + 60 * H)},
                         {"status": "available", "expires_at": iso(now + 48 * H)},
                         {"status": "redeemed", "expires_at": iso(now + 2 * H)},
                         {"status": "available", "expires_at": iso(now - H)}]}
        ends = codex.credit_expiries(d, now)
        self.assertEqual([round((e - now) / H) for e in ends], [48, 60])
        self.assertEqual(codex.credit_expiry(d, now), ends[0])
        self.assertEqual(codex.credit_expiries({"credits": "?"}, now), [])
        rc = ResetCredits(2, ends[0], expiries=[("", 1, e) for e in ends])
        self.check_rc(now, rc, "Codex")
        self.assertEqual(len(self.expiry()), 2)

    def test_a_different_credit_a_few_minutes_apart_is_not_the_same_one(self):
        # Codex 검토 지적 3: 한도 주기용 10분 허용 오차로는 5분 차이 재설정권이 같은 것으로 묶였다
        self.check(END - 10 * H, [("전체", 1, END)])
        self.check(END - 9 * H, [("전체", 1, END + 300)])
        self.assertEqual(len(self.expiry()), 2)

    def test_two_credits_seconds_apart_do_not_share_a_record(self):
        # Codex 재검토 지적: 30초 차이로 만료되는 두 장이 방금 만든 기록 하나를 같이 써서 한 장만 알렸다
        two = ResetCredits(2, END, expiries=[("전체", 1, END), ("전체", 1, END + 30)])
        self.check_rc(END - 2 * D, two)
        self.assertEqual(len(self.expiry()), 2)
        self.check_rc(END - 2 * D + 300, ResetCredits(2, END, expiries=[("전체", 1, END + 1), ("전체", 1, END + 29)]))
        self.assertEqual(len(self.expiry()), 2)                # 같은 자료를 다시 조회해도 그대로
        self.check_rc(END - 12 * H, two)
        self.assertEqual(len(self.expiry()), 4)
        self.check_rc(END - 11 * H, two)
        self.assertEqual(len(self.expiry()), 4)

    def test_no_repeat_when_the_time_moves_later_right_at_the_expiry(self):
        self.check(END - 10 * H, [("전체", 1, END)])
        self.check(END, [("전체", 1, END + 1)])                 # 지적 3: 기록을 먼저 지워 다시 알렸다
        self.assertEqual(len(self.expiry()), 1)

    def test_old_records_go_away_while_the_credit_count_is_unknown(self):
        # Codex 검토 지적 4: 작업 기록으로 대신한 조회(재설정권 정보 없음)만 이어져도 지난 기록은 지운다
        self.check(END - 10 * H, count=1, expires_at=END, title="Codex")
        self.assertIsNotNone(self.state())
        self.check_rc(END + H, None, "Codex")
        self.assertIsNone(self.state())
        self.assertEqual(len(self.expiry()), 1)

    def test_old_records_go_away_when_only_old_data_comes(self):
        self.check(END - 10 * H, count=1, expires_at=END, title="Codex")
        with mock.patch.object(notify.time, "time", return_value=END + H):
            self.n.check(Usage(self.provider, "Codex", data_at=END - 11 * H))      # 이미 본 것보다 옛 자료
        self.assertIsNone(self.state())

    def test_a_broken_record_is_dropped_and_the_rest_still_works(self):
        # Codex 검토 지적 5: stage가 목록이면 TypeError로 그 조회의 상태 저장이 통째로 빠졌다
        key = f"{self.provider}:rc_expiry"
        self.n.state.data[key] = [{"kind": "전체", "end": END, "stage": []}, "?", {"kind": 3, "end": END, "stage": "d3"},
                                  {"kind": "Fable", "end": END, "stage": "h24"}]
        self.check(END - 10 * H, [("전체", 1, END), ("Fable", 1, END)])
        self.assertEqual(len(self.expiry()), 1)                # 깨진 기록의 전체만 다시 알리고 Fable은 그대로
        self.assertEqual(sorted(r["kind"] for r in self.state()), ["Fable", "전체"])
        self.assertEqual(self.n.state[f"{self.provider}:seen"], END - 10 * H)
        self.n.state.data[key] = {"not": "a list"}
        self.check(END - 9 * H, [("Fable", 1, END)])
        self.assertEqual(len(self.expiry()), 2)

    def test_english_text(self):
        i18n.set_language("en")
        self.check(END - 2 * D, [("Full", 1, END)])
        self.assertEqual(self.sent, [("Reset credit expiring",
                                      f"Claude Full reset credit expires {fmt.clock_near(END)}")])


class CardAndClockTest(unittest.TestCase):
    def setUp(self):
        i18n.set_language("ko")

    def tearDown(self):
        i18n.set_language(None)

    def test_expiry_within_a_day_is_marked_urgent(self):
        from agent_usage.app import reset_lines, reset_rows
        now = T0
        rc = ResetCredits(2, now + 23 * H, [("전체", 1, now + 23 * H), ("Fable", 1, now + 25 * H)])
        rows = reset_rows(rc, now)
        self.assertEqual([urgent for *_, urgent in rows], [True, False])
        self.assertEqual([head + tail for head, _, tail, _ in rows], [text for text, _ in reset_lines(rc)])
        one = reset_rows(ResetCredits(1, now + 24 * H), now)       # 경계: 딱 24시간은 아직 아니다
        self.assertEqual([(bold, urgent) for _, bold, _, urgent in one], [(True, False)])
        self.assertTrue(reset_rows(ResetCredits(1, now + 24 * H - 1), now)[0][3])
        self.assertEqual(reset_rows(ResetCredits(1, None), now), [(t("rc_count", n=1), True, "", False)])
        self.assertEqual(reset_rows(ResetCredits(0), now), [(t("rc_none"), False, "", False)])

    def test_alert_color_comes_from_the_status_colors(self):
        from agent_usage.theme import DARK, LIGHT, STATUS
        self.assertIn(DARK["alert"], STATUS.values())
        self.assertIn(LIGHT["alert"], STATUS.values())

    def test_clock_near_says_tomorrow(self):
        noon = datetime.now().replace(hour=12, minute=0, second=0, microsecond=0)
        at = lambda days: (noon + timedelta(days=days)).replace(hour=7).timestamp()
        self.assertEqual(fmt.clock_near(at(1)), "내일 07:00")
        self.assertEqual(fmt.clock_near(at(0)), fmt.clock(at(0)))
        self.assertEqual(fmt.clock_near(at(2)), fmt.clock(at(2)))
        self.assertEqual(fmt.clock_near(None), "")


if __name__ == "__main__":
    unittest.main()
