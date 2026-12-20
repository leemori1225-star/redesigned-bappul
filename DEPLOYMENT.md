# WAGGU 프로젝트 실행 및 무료 클라우드 배포 가이드

## 1. 프로젝트 구조

- `backend/` — Java Spring Boot 4.1.2 REST API (로컬: H2 파일 DB, 배포: PostgreSQL)
- `frontend/` — React + Vite 반응형 웹 대시보드 (`main.png`, `tab2_1.png`, `tab2_2.png`, `tab3.png` 3개 탭 반영)
- `macro/source/` — 기존 파이썬 매크로 + `fco_mcr_api.py` (비동기 API 전송 & 원격 제어 폴링)

---

## 2. 로컬 테스트 방법

### ① 백엔드 실행 (`http://localhost:8080`)
- IntelliJ IDEA에서 `c:\ai_study\backend` 폴더를 열어 `WagguApplication` 실행
- 또는 터미널에서 Gradle 실행:
  ```powershell
  cd c:\ai_study\backend
  & "C:\Users\이영선\.gradle\wrapper\dists\gradle-9.8.2-bin\8wepis63pzuhrlfaiy04bagwu\gradle-9.8.2\bin\gradle.bat" bootRun
  ```
- 기본 설정(`local` 프로필)은 설치가 필요 없는 **H2 파일 DB(`./data/waggu`)** 를 사용하며, 최초 실행 시 데모 전적 데이터를 자동으로 넣습니다.
- 기본 관리자 계정: `admin` / `admin1234!`
- H2 콘솔: `http://localhost:8080/h2-console` (`jdbc:h2:file:./data/waggu`, user: `sa`, password: 빈칸)

### ② 프론트엔드 실행 (`http://localhost:5173`)
```powershell
cd c:\ai_study\frontend
npm install
npm run dev
```
- `vite.config.js` 프록시 덕분에 `/api/*` 요청이 자동으로 `http://localhost:8080`으로 전달됩니다.

### ③ 파이썬 매크로 연동
`macro/fco_settings.json` (또는 exe 옆 `fco_settings.json`)에 아래 4개 키를 추가하면 즉시 서버로 전송됩니다. (`macro/fco_settings.example.json` 참고)
```json
{
  "API_ENABLED": true,
  "API_BASE_URL": "http://localhost:8080",
  "API_KEY": "waggu-local-api-key-change-me",
  "NICKNAME": "와꾸대장밥풀"
}
```
> 현재 매크로 코드에 없는 **상대 닉네임**, **인게임 경기 시간**, **득점 선수 목록**은 서버 DB와 API에 이미 컬럼/필드로 준비되어 있습니다. 추후 OCR을 추가해서 `report_match_result(..., opponent_nickname=..., my_scorers=..., opp_scorers=...)`에 넘겨주면 화면에 바로 표시됩니다.

---

## 3. 무료 클라우드 배포 (추천 조합)

가장 안정적이고 무료 한도가 넉넉한 3티어 구성입니다:

| 역할 | 추천 서비스 (무료 티어) | 설정 포인트 |
|------|-------------------------|-------------|
| DB | **Neon** 또는 **Supabase** (PostgreSQL) | 무료 PostgreSQL 생성 후 JDBC URL 확인 |
| Backend | **Render** 또는 **Koyeb** (Docker) | `backend/Dockerfile` 배포, 환경변수 등록 |
| Frontend | **Vercel** 또는 **Cloudflare Pages** | `frontend` 루트 지정, `VITE_API_BASE_URL` 설정 |

### 단계별 체크리스트
1. **DB 생성 (Neon / Supabase)**:
   - PostgreSQL 데이터베이스 생성
   - `DATABASE_URL` 형식: `jdbc:postgresql://<host>:5432/<dbname>?sslmode=require`
2. **Backend 배포 (Render / Koyeb)**:
   - Root Directory: `backend`, Runtime: `Docker`
   - `backend/.env.example`을 참고해 환경변수 설정:
     - `SPRING_PROFILES_ACTIVE=prod`
     - `DATABASE_URL`, `DB_USERNAME`, `DB_PASSWORD`
     - `MACRO_API_KEY` (충분히 긴 랜덤 문자열로 변경!)
     - `ADMIN_PASSWORD` (강력한 비밀번호로 변경!)
     - `CORS_ALLOWED_ORIGINS` (배포된 프론트엔드 주소, 예: `https://waggu.vercel.app`)
     - `SEED_DEMO_DATA=false`
     - `REMOTE_REQUIRE_AUTH=true`
3. **Frontend 배포 (Vercel / Cloudflare Pages)**:
   - Root Directory: `frontend`
   - Build Command: `npm run build`, Output Directory: `dist`
   - 환경변수: `VITE_API_BASE_URL=https://<your-backend-url>`
4. **파이썬 매크로 설정 변경**:
   - `fco_settings.json`의 `API_BASE_URL`을 배포된 백엔드 URL로, `API_KEY`를 동일하게 변경

---

## 4. 주요 API 엔드포인트

| Method | Path | 인증 | 설명 |
|--------|------|------|------|
| GET | `/api/health` | 없음 | 서버 상태 확인 |
| GET | `/api/dashboard?nickname=...` | 없음 | 1번 탭 대시보드 데이터 |
| GET | `/api/statistics?nickname=...` | 없음 | 2번 탭 주간·랭킹·일별 통계 |
| GET | `/api/search?nickname=&startDate=&endDate=` | 없음 | 3번 탭 닉네임·기간 전적 검색 |
| POST | `/api/matches` | `X-API-Key` | 매크로 경기 결과 저장 |
| POST | `/api/live/status` | `X-API-Key` | 매크로 실시간 상태·점수·스크린샷 전송 |
| GET | `/api/commands/pending?nickname=...` | `X-API-Key` | 대기 중인 웹 원격 명령 조회 |
| POST | `/api/commands/{id}/ack` | `X-API-Key` | 원격 명령 처리 결과/스크린샷 회신 |
| POST | `/api/commands` | prod 시 로그인 | 웹 원격 버튼 명령 등록 |
| POST | `/api/auth/login` · `/register` · `/logout` | - | 로그인/회원가입/로그아웃 |
| GET | `/api/admin/users` | ADMIN | 관리자 유저·API Key 관리 |
