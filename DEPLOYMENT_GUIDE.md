# SchoolPick Web 배포 가이드

> 프론트엔드 개발 완료 후 EC2 서버에 배포하는 방법

---

## 1. 개발 환경 준비

### 필수 요구사항
- Node.js 18 이상
- Python 3.11 이상
- SSH 접속용 PEM 키 (`godingpick_ec2_key.pem`)

### 로컬 개발 서버 실행

```bash
# 프로젝트 폴더로 이동
cd /Users/hjw/Desktop/Real_Project/heartware_highschool/schoolpick-web

# 프론트엔드 개발 서버 (localhost:3000)
npm run dev

# 백엔드 개발 서버 (localhost:8000) - 별도 터미널에서
npm run dev:backend
```

---

## 2. 배포 방법

### 2.1 전체 배포 (프론트엔드 + 백엔드)

```bash
# 프로젝트 루트 폴더에서 실행
cd /Users/hjw/Desktop/Real_Project/heartware_highschool/schoolpick-web

# 배포 스크립트 실행
# 배포 스크립트 실행 (PowerShell)
.\deploy-git.ps1
```

**스크립트가 자동으로 수행하는 작업:**
1. 프론트엔드 빌드 (`npm run build`)
2. 빌드 결과물을 EC2로 전송
3. 백엔드 코드 압축 후 EC2로 전송
4. EC2에서 의존성 설치 (`pip install`)
5. 백엔드 서비스 재시작
6. Nginx 리로드
7. 헬스체크

프론트엔드만 수정한 경우에도 위 전체 배포 스크립트를 사용하면 됩니다. (`deploy-git.ps1`이 변경사항을 감지하여 처리)

---

## 3. 배포 확인

### 웹사이트 확인
- **URL**: https://web.godingpick.com
- 브라우저 캐시 때문에 옛날 화면이 보이면 **강력 새로고침**
  - Mac: `Cmd + Shift + R`
  - Windows: `Ctrl + Shift + R`

### API 헬스체크
```bash
curl https://web.godingpick.com/api/health
```

정상 응답:
```json
{"status":"healthy","database":"connected","version":"1.0.0"}
```

---

## 4. EC2 서버 접속 및 관리

### SSH 접속

```bash
ssh -i /Users/hjw/Desktop/Real_Project/godingpick_ec2_key.pem ubuntu@3.35.3.225
```

### 서비스 상태 확인

```bash
# 백엔드 서비스 상태
sudo systemctl status backend-teacher

# Nginx 상태
sudo systemctl status nginx
```

### 서비스 재시작

```bash
# 백엔드 재시작
sudo systemctl restart backend-teacher

# Nginx 재시작
sudo systemctl restart nginx
```

### 로그 확인

```bash
# 백엔드 로그 (실시간)
tail -f /home/ubuntu/backend-teacher/server.log

# Nginx 액세스 로그
tail -f /var/log/nginx/web.godingpick.com_access.log

# Nginx 에러 로그
tail -f /var/log/nginx/web.godingpick.com_error.log
```

---

## 5. 문제 해결

### 문제: 배포 후 사이트가 안 열림

1. **백엔드 상태 확인**
   ```bash
   sudo systemctl status backend-teacher
   ```

2. **포트 8000 사용 중인 프로세스 확인**
   ```bash
   sudo lsof -i :8000
   ```

3. **포트 점유 프로세스 종료 후 재시작**
   ```bash
   sudo fuser -k 8000/tcp
   sudo systemctl restart backend-teacher
   ```

### 문제: 프론트엔드 변경사항이 안 보임

1. **브라우저 강력 새로고침**: `Cmd + Shift + R`

2. **EC2에서 프론트엔드 파일 확인**
   ```bash
   ls -la /home/ubuntu/frontend-dist/
   ```

3. **Nginx 캐시 클리어**
   ```bash
   sudo systemctl restart nginx
   ```

### 문제: 빌드 실패 (Module not found)

```bash
# 프론트엔드 의존성 재설치
cd frontend-teacher
rm -rf node_modules
npm install
```

---

## 6. 서버 구조

```
EC2 서버 (3.35.3.225)
├── /home/ubuntu/
│   ├── frontend-dist/          # 프론트엔드 빌드 파일 (Nginx가 서빙)
│   ├── backend-teacher/        # 백엔드 코드
│   │   └── venv/               # Python 가상환경
│   └── backend-web.env         # 환경변수 파일
│
├── Nginx (포트 80, 443)
│   ├── 정적 파일 → /home/ubuntu/frontend-dist/
│   └── /api/* → localhost:8000 (백엔드로 프록시)
│
└── Systemd 서비스
    └── backend-teacher.service  # uvicorn 실행 관리
```

---

## 7. 환경변수 수정

EC2의 환경변수 파일 수정이 필요한 경우:

```bash
# SSH 접속 후
sudo nano /home/ubuntu/backend-web.env

# 수정 후 저장: Ctrl+O → Enter → Ctrl+X

# 서비스 재시작
sudo systemctl restart backend-teacher
```

---

## 8. 데이터베이스 정보

| 항목 | 값 |
|------|-----|
| Host | 3.35.3.225 |
| Port | 5432 |
| Database | schoolpick_web |
| User | postgres |

---

## 요약: 배포 순서

```
1. 코드 수정 및 로컬 테스트
   └── npm run dev

2. Git 커밋 & 푸시
   └── git add . && git commit -m "메시지" && git push

3. 배포 스크립트 실행
   └── .\deploy-git.ps1

4. 웹사이트 확인
   └── https://web.godingpick.com (강력 새로고침)
```
