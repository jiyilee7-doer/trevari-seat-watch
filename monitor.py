#!/usr/bin/env python3
"""트레바리 클럽 빈자리 감시 + 텔레그램 알림.

트레바리 상품 페이지는 SPA라 HTML만 봐서는 매진 여부를 알 수 없다.
대신 웹앱이 호출하는 상태 API를 정적 게스트 토큰으로 직접 폴링한다.

  GET https://product.trevari.co.kr/api/v2/products/status/{CLUB_ID}
  -> {"isRegistrable": false, "status": "꽉 찼어요!",
      "options": {"remainingSeats": 0, "data": [{"remainingStock": 0}, ...]}}

isRegistrable 이 true 로 바뀌거나 남은 자리가 생기면 텔레그램으로 알린다.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

# 트레바리 웹앱에 하드코딩된 정적 게스트 토큰(만료 없음, 로그인 불필요).
# 혹시 401 이 뜨기 시작하면 m.trevari.co.kr 의 네트워크 요청에서 새 토큰을 떠 갈아끼우면 된다.
GUEST_TOKEN = (
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9."
    "eyJpZCI6Imd1ZXN0Iiwic2NvcGUiOiJndWVzdCIsImlhdCI6MTUxODI1ODAxNX0."
    "8t38A8G4x2I5SyKyU1Ibm-pZ2GtlqjgUvIbT8OXzGek"
)

CLUB_ID = os.environ.get("CLUB_ID", "9ea12906-ccba-44c9-8ed5-7b67d5097554")
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
CHAT_ID = os.environ.get("CHAT_ID", "")

STATUS_URL = f"https://product.trevari.co.kr/api/v2/products/status/{CLUB_ID}"
PAGE_URL = f"https://m.trevari.co.kr/product/{CLUB_ID}"


def fetch_status():
    req = urllib.request.Request(
        STATUS_URL,
        headers={
            "authorization": f"Bearer {GUEST_TOKEN}",
            "accept": "application/json",
            "user-agent": "trevari-seat-watch/1.0",
        },
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.load(r)


def is_available(data: dict) -> bool:
    """빈자리가 있는지 판단한다.

    이 함수가 이 도구의 '두뇌'다. 무엇을 '등록 가능'으로 볼지의 정책 결정 지점.
    현재 규칙: 마스터 플래그(isRegistrable)가 켜지거나, 남은 좌석 수가 0보다 크거나,
    개별 모임 옵션 중 하나라도 재고가 생기면 -> 알림.
    (개별 모임 재고까지 보는 건, 마스터 플래그가 늦게 갱신될 경우의 안전망)
    """
    if data.get("isRegistrable"):
        return True
    options = data.get("options") or {}
    if (options.get("remainingSeats") or 0) > 0:
        return True
    for opt in options.get("data") or []:
        if (opt.get("remainingStock") or 0) > 0:
            return True
    return False


def send_telegram(text: str) -> dict:
    payload = urllib.parse.urlencode(
        {"chat_id": CHAT_ID, "text": text, "disable_web_page_preview": "false"}
    ).encode()
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage", data=payload
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.load(r)


def alert(data: dict) -> None:
    options = data.get("options") or {}
    seats = options.get("remainingSeats")
    seats_txt = seats if seats not in (None, "") else "확인 필요"
    text = (
        "🟢 트레바리 빈자리 발생!\n"
        f"상태: {data.get('status')}\n"
        f"남은 자리: {seats_txt}\n\n"
        f"지금 바로 등록 👉 {PAGE_URL}"
    )
    send_telegram(text)


def main() -> None:
    if "test" in sys.argv:
        send_telegram("🔔 테스트: 감시 봇이 살아있습니다.")
        print("test message sent")
        return

    loop = os.environ.get("LOOP") == "1"
    interval = int(os.environ.get("INTERVAL_SECONDS", "60"))
    run_minutes = float(os.environ.get("RUN_MINUTES", "0"))
    deadline = time.time() + run_minutes * 60 if run_minutes else None

    # 한 번의 실행(run) 안에서 상태 전환을 기억해 중복 알림을 막는다.
    # 매시간 새 run 이 시작되면 초기화되므로, 계속 열려 있을 땐 최대 1시간에 한 번 재알림.
    last_available = None

    while True:
        try:
            data = fetch_status()
            available = is_available(data)
            if available and last_available is not True:
                alert(data)
                print(f"[ALERT] {data.get('status')} seats={(data.get('options') or {}).get('remainingSeats')}")
            else:
                print(f"[ok] status={data.get('status')!r} available={available}")
            last_available = available
        except urllib.error.HTTPError as e:
            print(f"[http-error] {e.code} {e.reason}", file=sys.stderr)
        except Exception as e:  # noqa: BLE001 - 네트워크 일시 오류로 죽지 않게
            print(f"[error] {e!r}", file=sys.stderr)

        if not loop or (deadline and time.time() >= deadline):
            break
        time.sleep(interval)


if __name__ == "__main__":
    main()
