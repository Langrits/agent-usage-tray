"""화면 문구 (한국어 / English). 언어는 설정값 또는 Windows 표시 언어를 따른다."""
from __future__ import annotations

import ctypes

KO = {
    # 공통
    "app_title": "AI 사용량",
    "pct_left": "{pct}% 남음",
    "resets_in": "{cd} 초기화 · {clock}",
    "reset_done": "초기화됨 · 곧 새로 조회",
    "loading": "불러오는 중…",
    "refreshing": "새로 조회하는 중…",
    "updated": "{ago} 조회 · {n}분마다 자동",
    "no_services": "표시할 서비스가 없어요.\n설정에서 서비스를 켜 주세요.",
    "last_success": " (마지막 성공 {ago})",
    "experimental": "실험적",
    "source_api": "API",
    "source_logs": "작업 기록",
    # 한도 이름
    "w_5h": "5시간", "w_week": "주간", "w_month": "이번 달", "w_limit": "한도",
    "w_days": "{n}일", "w_hours": "{n}시간",
    "w_week_scoped": "주간({name})", "w_week_ext": "주간(외부 앱)", "w_daily_model": "{model} (하루)",
    # 시간
    "cd_days": "{d}일 {h}시간 뒤", "cd_hours": "{h}시간 {m}분 뒤", "cd_mins": "{m}분 뒤", "cd_done": "초기화됨",
    "today": "오늘 {hm}", "tomorrow": "내일 {hm}", "date": "{m}/{d}({wd}) {hm}", "weekdays": "월화수목금토일",
    "ago_now": "방금", "ago_m": "{m}분 전", "ago_h": "{h}시간 전",
    # 재설정권·부가 정보
    "rc_count": "재설정권 {n}개", "rc_expires": " · {clock} 소멸", "rc_none": "재설정권 없음",
    "rc_kind_count": "{kind} 재설정권 {n}개", "rc_kind_full": "전체", "rc_kind_5h": "5시간", "rc_kind_other": "기타",
    "extra_usage": "추가 사용: ${used}", "extra_usage_limit": "추가 사용: ${used} / ${limit}",
    "week_breakdown": "이번 주 사용처: {rows}",
    "credits_unlimited": "크레딧: 무제한", "credits_balance": "크레딧 잔액: {b}", "limit_reached": "현재 한도 도달",
    "codex_api_fallback": "API 조회 실패로 작업 기록 사용 ({err})",
    "unlimited": "무제한", "more_models": "그 밖에 모델 {n}개",
    "gemini_note": "실험적 · 실제 한도와 다를 수 있어요",
    "gemini_credits": "AI 크레딧: {n}",
    # 오류·안내
    "err_fetch": "조회 실패: {err}",
    "hint_fetch": "인터넷 연결을 확인해 주세요. 계속되면 서비스 주소가 바뀐 것일 수 있어요",
    "err_no_login": "{title} 로그인 정보가 없어요",
    "err_expired": "{title} 로그인이 만료됐어요",
    "err_rate_limited": "조회가 너무 잦아 잠시 막혔어요",
    "hint_rate_limited": "몇 분 뒤 자동으로 다시 조회해요",
    "err_storage": "{title} 저장소를 열지 못했어요 ({err})",
    "hint_claude_login": "터미널에서 claude 를 실행하고 /login 으로 로그인해 주세요",
    "hint_claude_relogin": "다시 로그인을 누르고 브라우저에서 승인해 주세요",
    "relogin": "다시 로그인", "relogin_running": "브라우저에서 로그인하는 중…",
    "hint_claude_run": "터미널에서 claude 를 한 번 실행하면 갱신돼요 (설정에서 자동 갱신을 켤 수도 있어요)",
    "hint_codex_login": "Codex 앱이나 CLI에서 로그인하고 한 번 사용하면 표시돼요",
    "hint_cursor_install": "Cursor 앱이 설치돼 있는지 확인해 주세요",
    "hint_cursor_login": "Cursor 앱에서 로그인해 주세요",
    "hint_cursor_open": "Cursor 앱을 한 번 열면 갱신돼요",
    "hint_gemini_login": "터미널에서 gemini 를 실행해 Google 계정으로 로그인해 주세요",
    "hint_gemini_run": "터미널에서 gemini 를 한 번 실행하면 갱신돼요",
    "err_no_data": "{title} 사용 기록을 찾지 못했어요",
    "err_format": "응답에 사용량 숫자가 없어요 (서비스 형식이 바뀌었을 수 있어요)",
    # 트레이
    "menu_toggle": "열기 / 닫기", "menu_refresh": "지금 새로고침", "menu_pin": "화면에 고정",
    "menu_history": "사용 기록 그래프", "menu_settings": "설정…", "menu_quit": "종료",
    "menu_activity": "작업 현황",
    "tooltip": "남은 양 · {parts}", "tooltip_attention": "{title} 확인 필요",
    # 알림
    "n_reset_title": "한도 초기화", "n_reset": "{name} 한도가 초기화됐어요 · 지금 {r}% 남음",
    "n_low_title": "사용량 부족", "n_low": "{name} {r}% 남음", "n_low_when": " · 초기화 {when}",
    "n_rc_title": "재설정권", "n_rc": "{title} 재설정권이 생겼어요 · {n}개 보유",
    "n_rc_exp_title": "재설정권 만료 임박",
    "n_rc_exp_one": "{name} 재설정권 1장이 {when}에 만료돼요",
    "n_rc_exp_n": "{name} 재설정권 {n}장이 {when}에 만료돼요",
    "n_rc_exp_many": "{name} 재설정권 {n}장 중 가장 이른 것이 {when}에 만료돼요",
    "n_rc_exp_where_claude": " · Claude 설정 > 사용량에서 쓸 수 있어요",
    "n_early_title": "이른 초기화",
    "n_early": "{name} 한도가 예정보다 일찍 초기화됐어요 · 원래 {planned} · 지금 {r}% 남음",
    # 카드의 이른 초기화 배지와, 배지에 마우스를 올리면 나오는 설명
    "early_badge": "갱신",
    "early_title": "예정보다 일찍 초기화됨", "early_at": "• 초기화된 시각: {when}",
    "early_planned": "• 원래 예정: {when}", "early_between": "{a} ~ {b} 사이",
    "early_next": "• 다음 초기화: 초기화 후 처음 쓴 때부터 {span} 뒤",
    "span_week": "7일", "span_5h": "5시간",
    "n_many": "AI 사용량 알림 {n}건",
    # 사용 기록 패널
    "h_title": "사용 기록", "h_used": "사용한 비율", "h_empty": "아직 기록이 없어요",
    "g_24h": "24시간", "g_7d": "7일", "g_30d": "30일", "g_hour": "{h}시",
    # 작업 현황 패널 (진행 중인 작업만)
    "a_title": "작업 현황", "a_count": "{n}개", "a_none": "진행 중인 작업이 없어요", "a_loading": "확인하는 중…",
    "a_more": "그 밖에 {n}개", "a_error": "{names} 기록을 읽지 못했어요",
    "a_running": "작업 중", "a_waiting": "권한·답변 대기", "a_limited": "한도 초과로 중단", "a_stalled": "{d}째 기록 없음",
    "a_resets": "{clock} 초기화", "a_reset_done": "한도 초기화됨",
    "dur_m": "{m}분", "dur_h": "{h}시간", "dur_hm": "{h}시간 {m}분",
    # 설정
    "s_title": "설정", "s_services": "서비스", "s_alerts": "알림", "s_general": "일반",
    "s_mode_auto": "자동", "s_mode_show": "표시", "s_mode_hide": "숨김",
    "s_mode_help": "자동: 이 PC에 로그인 정보가 있을 때만 팝업에 보여요",
    "s_connected": "연결됨", "s_not_connected": "로그인 없음",
    "s_low": "사용량 부족 알림", "s_low_help": "남은 양이 기준 이하로 내려가면 알려요",
    "s_threshold": "알림 기준", "s_threshold_help": "남은 양",
    "s_reset": "초기화·재설정권 알림", "s_reset_help": "한도가 초기화되거나(예정보다 이른 초기화 포함) 재설정권이 생기면 알려요. 재설정권 만료 3일 전·하루 전에도 알려요",
    "s_refresh": "조회 주기", "s_minutes": "{n}분",
    "s_auto_refresh": "로그인 자동 갱신",
    "s_auto_refresh_help": "Claude·Gemini 로그인이 만료되면 갱신해서 CLI 파일에 다시 저장해요",
    "s_autostart": "윈도우 시작 시 자동 실행",
    "s_language": "언어", "s_lang_auto": "자동",
    "s_theme": "테마", "s_theme_auto": "자동", "s_theme_light": "밝게", "s_theme_dark": "어둡게",
    "s_data": "데이터 폴더 열기",
}

EN = {
    "app_title": "AI Usage",
    "pct_left": "{pct}% left",
    "resets_in": "resets {cd} · {clock}",
    "reset_done": "reset · refreshing soon",
    "loading": "Loading…",
    "refreshing": "Refreshing…",
    "updated": "Updated {ago} · every {n} min",
    "no_services": "Nothing to show.\nTurn on a service in Settings.",
    "last_success": " (last success {ago})",
    "experimental": "beta",
    "source_api": "API",
    "source_logs": "session logs",
    "w_5h": "5-hour", "w_week": "Weekly", "w_month": "This month", "w_limit": "Limit",
    "w_days": "{n}-day", "w_hours": "{n}-hour",
    "w_week_scoped": "Weekly ({name})", "w_week_ext": "Weekly (external apps)", "w_daily_model": "{model} (daily)",
    "cd_days": "in {d}d {h}h", "cd_hours": "in {h}h {m}m", "cd_mins": "in {m}m", "cd_done": "reset",
    "today": "today {hm}", "tomorrow": "tomorrow {hm}", "date": "{wd} {m}/{d} {hm}", "weekdays": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
    "ago_now": "just now", "ago_m": "{m}m ago", "ago_h": "{h}h ago",
    "rc_count": "Reset credits: {n}", "rc_expires": " · expires {clock}", "rc_none": "No reset credits",
    "rc_kind_count": "{kind} reset credits: {n}", "rc_kind_full": "Full", "rc_kind_5h": "5-hour", "rc_kind_other": "Other",
    "extra_usage": "Extra usage: ${used}", "extra_usage_limit": "Extra usage: ${used} / ${limit}",
    "week_breakdown": "This week: {rows}",
    "credits_unlimited": "Credits: unlimited", "credits_balance": "Credit balance: {b}", "limit_reached": "Limit reached",
    "codex_api_fallback": "API failed, using session logs ({err})",
    "unlimited": "Unlimited", "more_models": "{n} more models",
    "gemini_note": "Beta · may differ from your actual limits",
    "gemini_credits": "AI credits: {n}",
    "err_fetch": "Fetch failed: {err}",
    "hint_fetch": "Check your connection. If this keeps happening, the service may have changed.",
    "err_no_login": "No {title} login found",
    "err_expired": "{title} login expired",
    "err_rate_limited": "Too many requests, temporarily blocked",
    "hint_rate_limited": "Will retry automatically in a few minutes",
    "err_storage": "Couldn't open {title} storage ({err})",
    "hint_claude_login": "Run `claude` in a terminal and sign in with /login",
    "hint_claude_relogin": "Click Sign in again, then approve in your browser",
    "relogin": "Sign in again", "relogin_running": "Signing in in your browser…",
    "hint_claude_run": "Run `claude` once in a terminal to renew it (or turn on auto-renew in Settings)",
    "hint_codex_login": "Sign in to the Codex app or CLI and use it once",
    "hint_cursor_install": "Make sure the Cursor app is installed",
    "hint_cursor_login": "Sign in to the Cursor app",
    "hint_cursor_open": "Open the Cursor app once to renew it",
    "hint_gemini_login": "Run `gemini` in a terminal and sign in with Google",
    "hint_gemini_run": "Run `gemini` once in a terminal to renew it",
    "err_no_data": "No {title} usage data found",
    "err_format": "No usage numbers in the response (the service may have changed)",
    "menu_toggle": "Open / Close", "menu_refresh": "Refresh now", "menu_pin": "Pin to screen",
    "menu_history": "Usage history", "menu_settings": "Settings…", "menu_quit": "Quit",
    "menu_activity": "Agent activity",
    "tooltip": "Left · {parts}", "tooltip_attention": "{title} needs attention",
    "n_reset_title": "Limit reset", "n_reset": "{name} has reset · {r}% left",
    "n_low_title": "Running low", "n_low": "{name}: {r}% left", "n_low_when": " · resets {when}",
    "n_rc_title": "Reset credit", "n_rc": "{title}: new reset credit · {n} available",
    "n_rc_exp_title": "Reset credit expiring",
    "n_rc_exp_one": "{name} reset credit expires {when}",
    "n_rc_exp_n": "{name}: {n} reset credits expire {when}",
    "n_rc_exp_many": "{name}: the earliest of {n} reset credits expires {when}",
    "n_rc_exp_where_claude": " · Use it in Claude under Settings > Usage",
    "n_early_title": "Early reset",
    "n_early": "{name} reset earlier than planned (was {planned}) · {r}% left",
    "early_badge": "Renewed",
    "early_title": "Reset earlier than planned", "early_at": "• Reset at: {when}",
    "early_planned": "• Planned: {when}", "early_between": "between {a} and {b}",
    "early_next": "• Next reset: {span} after your first use since the reset",
    "span_week": "7 days", "span_5h": "5 hours",
    "n_many": "AI Usage: {n} alerts",
    "h_title": "Usage history", "h_used": "used %", "h_empty": "No history yet",
    "g_24h": "24h", "g_7d": "7d", "g_30d": "30d", "g_hour": "{h}:00",
    "a_title": "Agent activity", "a_count": "{n} active", "a_none": "Nothing in progress", "a_loading": "Checking…",
    "a_more": "{n} more", "a_error": "Couldn't read {names} logs",
    "a_running": "Running", "a_waiting": "Waiting for you", "a_limited": "Stopped by usage limit",
    "a_stalled": "No activity for {d}",
    "a_resets": "resets {clock}", "a_reset_done": "limit has reset",
    "dur_m": "{m}m", "dur_h": "{h}h", "dur_hm": "{h}h {m}m",
    "s_title": "Settings", "s_services": "Services", "s_alerts": "Alerts", "s_general": "General",
    "s_mode_auto": "Auto", "s_mode_show": "Show", "s_mode_hide": "Hide",
    "s_mode_help": "Auto: shown in the popup only when this PC has a login for it",
    "s_connected": "Connected", "s_not_connected": "Not signed in",
    "s_low": "Low usage alert", "s_low_help": "Alert when the remaining amount drops to the threshold",
    "s_threshold": "Threshold", "s_threshold_help": "Remaining",
    "s_reset": "Reset alerts", "s_reset_help": "Alert when a limit resets (also earlier than planned) or a reset credit arrives, and 3 days and 1 day before a reset credit expires",
    "s_refresh": "Refresh every", "s_minutes": "{n} min",
    "s_auto_refresh": "Renew logins automatically",
    "s_auto_refresh_help": "When a Claude or Gemini login expires, renew it and save it back to that CLI's file",
    "s_autostart": "Start with Windows",
    "s_language": "Language", "s_lang_auto": "Auto",
    "s_theme": "Theme", "s_theme_auto": "Auto", "s_theme_light": "Light", "s_theme_dark": "Dark",
    "s_data": "Open data folder",
}

STRINGS = {"ko": KO, "en": EN}
_lang = "en"


def system_language() -> str:
    try:
        langid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        return "ko" if langid & 0x3FF == 0x12 else "en"
    except (AttributeError, OSError):
        return "en"


def set_language(choice: str | None) -> None:
    global _lang
    _lang = choice if choice in STRINGS else system_language()


def lang() -> str:
    return _lang


def t(key: str, **kw):
    s = STRINGS[_lang].get(key, EN.get(key, key))
    return s.format(**kw) if kw and isinstance(s, str) else s


set_language(None)
