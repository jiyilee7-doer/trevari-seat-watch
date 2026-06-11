# trevari-seat-watch

트레바리 클럽의 빈자리(예약 취소)를 1분 주기로 감시해 텔레그램으로 알린다.

## 동작 원리
- 트레바리 상태 API(`/api/v2/products/status/{CLUB_ID}`)를 정적 게스트 토큰으로 폴링.
- `isRegistrable` 가 true 가 되거나 남은 자리가 생기면 텔레그램 알림 + 등록 페이지 딥링크 전송.
- GitHub Actions 가 매시간 실행되고, 한 번의 실행 안에서 57분간 60초마다 확인 → 무료로 사실상 1분 주기.

## 설정
GitHub 저장소 → Settings → Secrets and variables → Actions 에 두 개 등록:
- `BOT_TOKEN` : BotFather 가 준 봇 토큰
- `CHAT_ID`   : 내 텔레그램 chat_id

다른 클럽을 감시하려면 `.github/workflows/watch.yml` 의 `CLUB_ID` 만 바꾸면 된다
(클럽 URL `m.trevari.co.kr/product/<여기>` 의 값).

## 로컬 테스트
```bash
BOT_TOKEN=xxx CHAT_ID=yyy python3 monitor.py        # 1회 확인
BOT_TOKEN=xxx CHAT_ID=yyy python3 monitor.py test    # 텔레그램 발신 테스트
```

## 멈추려면
등록에 성공했거나 더 필요 없으면: 저장소 → Actions 탭 → 이 워크플로 → `···` → Disable workflow.
