"""부족·초기화·재설정권(생김, 만료 임박) 알림 판단. 같은 알림을 반복하지 않도록 상태를 파일에 남긴다.

예정보다 이른 초기화: 예정 초기화 시각이 한참 남았는데 사용량이 줄고 새 주기가 시작되면, 서비스가 한도를
예정보다 일찍 초기화한 것이다 (OpenAI는 Codex 한도를 전체 사용자에게 수시로 초기화한다).
사용자가 재설정권을 쓴 경우는 뺀다. 재설정권 개수가 사용량보다 한 조회 늦게 줄어들 수 있어서, 후보로 두었다가
다음 조회에서 확정한다. 확정한 기록은 그 주기가 끝날 때까지 카드의 "갱신" 배지에 쓴다.
"""
from __future__ import annotations

import time

from .format import clock, clock_near, countdown
from .i18n import t
from .models import Usage
from .store import JsonFile

# 서비스가 알려 주는 초기화 시각은 조회할 때마다 조금씩 흔들린다(Claude는 1초 안쪽).
# 이 정도 차이는 같은 한도 주기로 봐야 같은 부족 알림이 반복되지 않는다.
CYCLE_TOLERANCE_S = 600
# 같은 주기 안에서는 남은 양이 문턱보다 이만큼(%p) 넘게 회복해야 부족 알림을 다시 보낸다.
# 문턱 근처에서 19% → 21% → 19%처럼 흔들려도 한 번만, 재설정권 등으로 크게 회복한 뒤에는 다시 알린다.
REARM_MARGIN = 10
# 예정 초기화까지 이보다 많이 남았을 때 새 주기가 시작되면 "예정보다 일찍 초기화"로 본다
EARLY_MARGIN_S = 3600
EARLY_FIELDS = ("after", "seen", "planned")   # 직전 조회 시각, 초기화를 확인한 시각, 원래 예정 시각
# 마지막으로 본 자료의 시각이 지금보다 이만큼 넘게 미래면 PC 시계가 뒤로 간 것으로 보고 새 자료를 받는다
CLOCK_BACK_S = 60
# 재설정권 만료 알림 단계: 만료까지 남은 시간이 이 안으로 들어오면 한 번씩 알린다 (가까운 단계부터 적는다).
# 앱이 꺼져 있다가 두 단계를 모두 지나 켜지면 가장 가까운 단계만 알린다.
EXPIRY_STAGES = (("h24", 24 * 3600), ("d3", 3 * 86400))
EXPIRY_RANK = {"d3": 1, "h24": 2}
# 같은 재설정권으로 볼 소멸 시각 차이. 서비스가 주는 시각은 1초 안쪽으로 흔들린다. 한도 주기용 허용 오차(10분)는
# 몇 분 차이로 소멸하는 다른 재설정권을 같은 것으로 볼 수 있어 따로 좁게 둔다
EXPIRY_TOLERANCE_S = 60
URGENT_EXPIRY_S = EXPIRY_STAGES[0][1]     # 카드에서 소멸 시각을 경고색으로 보이는 기준
# 재설정권을 쓰는 곳 안내 문구. 확인된 서비스만 넣는다 (Codex는 앱 화면 위치를 확인하지 못해 넣지 않았다)
EXPIRY_WHERE = {"claude": "n_rc_exp_where_claude"}


def same_cycle(a, b) -> bool:
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) < CYCLE_TOLERANCE_S
    return a == b


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


class Notifier:
    def __init__(self, settings: JsonFile, send):
        self.settings = settings
        self.send = send                      # send(title, message)
        self.state = JsonFile("notify_state.json")

    def early_reset(self, provider: str, window_key: str) -> dict | None:
        """그 한도의 확정된 이른 초기화 기록 {"after", "seen", "planned"}. 없으면 None."""
        entry = self.state[f"{provider}:{window_key}"]
        early = entry.get("early") if isinstance(entry, dict) else None
        return early if isinstance(early, dict) and _num(early.get("seen")) and _num(early.get("planned")) else None

    def _credits(self, usage: Usage) -> str | None:
        """지난 조회와 비교한 재설정권: "used"(줄었다 = 사용자가 썼다) / "same"(줄지 않았다) /
        None(알 수 없다: 전에는 개수를 받았는데 이번 조회에는 없다. 예: Codex 작업 기록으로 대신한 조회)."""
        prev = self.state[f"{usage.provider}:reset_credits"]
        if usage.reset_credits is None:
            return None if _num(prev) else "same"     # 재설정권 정보가 원래 없는 서비스는 줄지 않은 것으로 본다
        return "used" if _num(prev) and usage.reset_credits.count < prev else "same"

    def _expire(self, usage: Usage, now: float) -> None:
        """주기가 끝난 한도의 이른 초기화 기록·후보를 지운다 (새 자료가 오지 않아 판단을 건너뛸 때)."""
        for w in usage.windows:
            entry = self.state[f"{usage.provider}:{w.key}"]
            if isinstance(entry, dict) and _num(entry.get("resets_at")) and now >= entry["resets_at"]:
                entry.pop("early", None)
                entry.pop("early_pending", None)

    def _credit_expiry(self, usage: Usage, now: float, notify: bool) -> None:
        """재설정권마다 만료 3일 전·24시간 전에 한 번씩 알린다.

        같은 재설정권(종류 + 만료 시각)에 보낸 단계를 상태 파일에 남겨 반복하지 않는다. 만료 시각이 다른
        새 재설정권이 오면 다시 알린다. 만료가 지난 기록은 지운다. 알림이 꺼져 있으면 보낸 것으로 적지 않아서,
        나중에 켜면 그때의 가장 가까운 단계를 한 번 알린다. 재설정권 정보가 없는 조회(usage.reset_credits가
        None)에서는 지난 기록만 지운다.
        """
        key = f"{usage.provider}:rc_expiry"
        saved = self.state[key]
        # 깨진 항목은 버린다. 서비스가 준 시각이 조금 뒤로 흔들려도 같은 기록에 맞도록 허용 오차만큼 더 둔다
        records = [r for r in saved if isinstance(r, dict) and isinstance(r.get("kind"), str)
                   and isinstance(r.get("stage"), str) and r["stage"] in EXPIRY_RANK and _num(r.get("end"))
                   and r["end"] + EXPIRY_TOLERANCE_S > now] if isinstance(saved, list) else []
        rc = usage.reset_credits
        exact = bool(rc and rc.expiries)          # 소멸 시각별 개수를 안다. 모르면 종류별 개수와 가장 이른 시각만 안다
        items = (rc.expiries or rc.kinds or [("", rc.count, rc.expires_at)]) if rc and notify else []
        free = list(records)       # 이번 조회의 항목과 아직 짝짓지 않은 저장 기록. 기록 하나는 항목 하나에만 쓴다
        for kind, n, end in items:
            if not _num(n) or n < 1 or not _num(end) or end <= now:
                continue
            near = [r for r in free if r["kind"] == kind and abs(r["end"] - end) < EXPIRY_TOLERANCE_S]
            rec = min(near, key=lambda r: abs(r["end"] - end)) if near else None
            if rec:
                free.remove(rec)
            stage = next((s for s, secs in EXPIRY_STAGES if end - now <= secs), None)
            if stage is None:
                continue
            if rec and EXPIRY_RANK[rec["stage"]] >= EXPIRY_RANK[stage]:
                continue
            text = "n_rc_exp_one" if n == 1 else ("n_rc_exp_n" if exact else "n_rc_exp_many")
            where = EXPIRY_WHERE.get(usage.provider)
            self.send(t("n_rc_exp_title"),
                      t(text, name=f"{usage.title} {kind}".strip(), n=int(n), when=clock_near(end))
                      + (t(where) if where else ""))
            if rec:
                rec["stage"] = stage
            else:
                records.append({"kind": kind, "end": end, "stage": stage})
        if records:
            self.state.data[key] = records
        else:
            self.state.data.pop(key, None)

    def check(self, usage: Usage) -> None:
        if not usage.ok:
            return
        now = time.time()
        seen = min(usage.data_at or now, now)      # 이 데이터의 기준 시각
        last_key = f"{usage.provider}:seen"
        last = self.state[last_key]
        if _num(last) and seen <= last <= now + CLOCK_BACK_S:
            # 이미 본 것보다 오래된(또는 같은) 자료: 예를 들어 조회가 실패해 다시 읽은 옛 작업 기록.
            # 이것으로 판단하면 지난 상태로 되돌아가 같은 초기화를 두 번 알리게 되므로 판단도 저장도 하지 않는다
            # (재설정권 개수도). 마지막 시각이 지금보다 미래면 PC 시계가 뒤로 간 것이라 새 자료로 받는다
            self._expire(usage, now)
            self._credit_expiry(Usage(usage.provider, usage.title), now, False)     # 지난 만료 기록만 지운다
            self.state.save()
            return
        threshold = self.settings["low_threshold"]
        notify_reset = bool(self.settings["notify_reset"])
        credits = self._credits(usage)
        for w in usage.windows:
            if w.used_pct is None:
                continue
            key = f"{usage.provider}:{w.key}"
            prev = self.state[key]
            prev = prev if isinstance(prev, dict) and _num(prev.get("used")) else {}
            remaining = 100 - w.used_pct
            name = f"{usage.title} {w.label}"
            planned = prev.get("resets_at")
            passed = _num(planned) and now >= planned - 60
            early, pending = prev.get("early"), prev.get("early_pending")

            # 지난 조회에서 찾은 이른 초기화 후보를 확정한다. 그사이 재설정권이 줄었으면 직접 쓴 것이라 뺀다
            if not isinstance(pending, dict):
                pending = None
            elif _num(planned) and now >= planned:     # 확정하기 전에 그 주기도 끝났다
                pending = None
            elif credits == "used":
                if notify_reset and pending.get("big"):     # 재설정권으로 초기화: 지금까지처럼 일반 초기화 알림
                    self.send(t("n_reset_title"), t("n_reset", name=name, r=f"{remaining:.0f}"))
                pending = None
            elif credits == "same":
                early = {k: pending.get(k) for k in EARLY_FIELDS}
                if notify_reset:
                    self.send(t("n_early_title"), t("n_early", name=name, planned=clock(early["planned"]),
                                                    r=f"{remaining:.0f}"))
                pending = None
            # credits is None: 재설정권 개수를 모르는 조회라 다음 조회로 미룬다
            if early and _num(planned) and now >= planned:     # 일찍 시작한 주기도 끝났다
                early = None

            if prev:
                dropped = w.used_pct < prev["used"] - 5
                big_drop = w.used_pct < prev["used"] - 20    # 재설정권을 쓴 경우 등
                new_cycle = _num(planned) and _num(w.resets_at) and w.resets_at > planned + CYCLE_TOLERANCE_S
                is_early = new_cycle and w.used_pct < prev["used"] - 0.5 and seen < planned - EARLY_MARGIN_S
                if is_early:
                    early = None                   # 전에 일찍 시작한 주기는 이번 초기화로 끝났다
                if is_early and credits != "used":     # 알림은 다음 조회에서 확정할 때 보낸다
                    pending = {"after": prev.get("ts"), "seen": seen, "planned": planned, "big": big_drop}
                elif notify_reset and ((passed and dropped) or big_drop):
                    self.send(t("n_reset_title"), t("n_reset", name=name, r=f"{remaining:.0f}"))

            low_cycle = prev.get("low_cycle")
            # 이번 한도 주기의 표식. 초기화 시각이 없는 한도도 한 번은 알리도록 별도 값을 쓴다
            cycle = w.resets_at if w.resets_at is not None else "no-reset-time"
            if self.settings["notify_low"] and remaining <= threshold:
                if not same_cycle(low_cycle, cycle):
                    when = countdown(w.resets_at)
                    self.send(t("n_low_title"), t("n_low", name=name, r=f"{remaining:.0f}")
                              + (t("n_low_when", when=when) if when else ""))
                    low_cycle = cycle
            elif remaining > threshold + REARM_MARGIN:
                low_cycle = None

            entry = {"used": w.used_pct, "resets_at": w.resets_at, "low_cycle": low_cycle, "ts": seen}
            if early:
                entry["early"] = early
            if pending:
                entry["early_pending"] = pending
            self.state.data[key] = entry

        if usage.reset_credits is not None:
            key = f"{usage.provider}:reset_credits"
            prev_count = self.state[key]
            if notify_reset and prev_count is not None and usage.reset_credits.count > prev_count:
                self.send(t("n_rc_title"), t("n_rc", title=usage.title, n=usage.reset_credits.count))
            self.state.data[key] = usage.reset_credits.count
        self._credit_expiry(usage, now, notify_reset)
        self.state.data[last_key] = seen
        self.state.save()
