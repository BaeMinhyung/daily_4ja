# 日日四字 @daily_4ja — 오늘의 사자성어 자동 생성·게시

매일 밤 Claude가 다음 날의 사자성어를 만들고, 미리보기를 보낸 뒤, 아침 7시에 인스타그램에 올립니다.

```
21:00  ① 생성   날짜 정보(요일·절기·기념일·명절) 계산 → Claude가 사자성어 작성
                → 자동 검증(4글자·훈음·중복·카드 크기) → 카드 이미지·캡션 생성
       ② 미리보기  GitHub 이슈로 카드와 캡션을 보여 줌 (GitHub 알림 메일 발송)
                → 댓글로  /다시  /다시 요청사항  /건너뛰기  /게시
07:00  ③ 게시   건너뛰기가 아니면 인스타그램에 게시 → 이슈에 게시 링크 남기고 닫기
```

AI 생성이 3번 모두 실패하면 검수된 **예비 목록**(`data/backup_pool.json`)에서 하나를 씁니다.
전날 밤 생성이 아예 실패했으면 아침 게시 직전에 한 번 더 만듭니다.

## 폴더 구성

| 경로 | 내용 |
|---|---|
| `daily4ja/calendar_kr.py` | 날짜 정보 계산 (24절기, 기념일, 음력 명절) |
| `daily4ja/generate.py` | Claude로 생성 + 검증 + 저장 |
| `daily4ja/card.py` | 카드 이미지·캡션 만들기 |
| `daily4ja/preview.py` | 미리보기 이슈 본문 |
| `daily4ja/post.py` | 인스타그램 게시 / 계정 확인 / 토큰 연장 |
| `data/entries/` | 날짜별 내용 (직접 고쳐도 됨 → 카드 자동으로 다시 그림) |
| `data/review/` | 검수 메모 (경고, 생성 방식) |
| `data/backup_pool.json` | 예비 사자성어 |
| `cards/`, `captions/` | 카드 이미지(JPEG)와 캡션 |
| `posted/` | 게시 기록 (중복 게시 방지) |

| 워크플로 | 언제 |
|---|---|
| `1. 전날 밤 생성 + 미리보기` | 매일 21:00, 또는 직접 실행 |
| `2. 미리보기 댓글 명령` | 미리보기 이슈에 `/다시`, `/건너뛰기`, `/게시` 댓글 |
| `3. 직접 고친 내용 다시 그리기` | `data/entries/*.json` 을 고쳐 저장했을 때 |
| `4. 아침 7시 게시` | 매일 06:30 시작 → 07:00 정각 게시 |
| `5. 인스타그램 토큰 연장` | 매주 월요일 |

## 처음 한 번만 하는 설정

### 1. 저장소
- **Public** 저장소여야 합니다 (인스타그램이 카드 이미지를 공개 주소로 가져감). 키와 토큰은 Secret에 따로 보관되어 공개되지 않습니다.
- Settings → Actions → General → Workflow permissions: **Read and write permissions** 선택

### 2. Claude API 키
1. <https://platform.claude.com> 에 가입 → 결제 수단 등록 → **API Keys** 에서 키 발급
2. 저장소 Secret `ANTHROPIC_API_KEY` 로 등록
- 사용 모델: Claude Opus 5.6 (`claude-opus-5-6`). 하루 한 번 짧은 요청이라 비용은 한 달 몇천 원 수준입니다.
- 이 모델은 API 데이터를 30일 보관하는 조직에서만 쓸 수 있습니다. 데이터 미보관(ZDR) 조직이면 저장소 Variables 에 `CLAUDE_MODEL=claude-opus-5-5` 를 넣고 워크플로 env 에 연결하세요.
- 안전 필터가 요청을 거절하면 서버가 다른 모델로 자동 재시도합니다 (`fallbacks: "default"`).

### 3. 인스타그램
1. <https://developers.facebook.com> → 앱 만들기 → 사용 사례 **Instagram에서 메시지 및 콘텐츠 관리**
2. Instagram 로그인 API 설정 → 권한 `instagram_business_basic`, `instagram_business_content_publish`
3. **토큰 생성** → `@daily_4ja` 로 로그인 → 토큰 복사 → Secret `IG_ACCESS_TOKEN`
4. 계정 번호 확인 → Secret `IG_USER_ID`
   ```bash
   IG_ACCESS_TOKEN="토큰" python -m daily4ja.post --whoami
   ```
   (컴퓨터에서 실행이 어려우면 `IG_ACCESS_TOKEN`만 등록하고 워크플로 5를 수정해 `--whoami`를 실행해도 됩니다.)

### 4. 토큰 자동 연장용 GitHub 토큰
GitHub → Settings → Developer settings → **Fine-grained tokens** → 이 저장소만, 권한 **Secrets: Read and write** → Secret `GH_PAT`

### 5. 시험
1. Actions → **1. 전날 밤 생성 + 미리보기** → Run workflow → 미리보기 이슈가 생기는지 확인
2. Actions → **4. 아침 7시 게시** → Run workflow (`dry_run` 켠 채로) → 날짜·이미지·캡션 확인
3. `dry_run` 끄고 한 번 실행 → 실제 게시 확인

## 내 컴퓨터에서 실행 (선택)
```bash
pip install -r requirements.txt          # + 폰트: sudo apt install fonts-noto-cjk fonts-noto-cjk-extra
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
python -m daily4ja.calendar_kr 2027-02-07  # 날짜 정보 보기
python -m daily4ja.generate 2027-01-10     # 생성 (이미 있으면 --force)
```
