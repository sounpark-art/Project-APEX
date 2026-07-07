# Project APEX Private Alpha

나와 내가 허용한 사람들만 사용하는 Private Quant Investment Platform.

## 포함 기능 v0.1

- FastAPI backend
- PostgreSQL database
- Redis container
- 관리자 로그인
- 초대코드 생성
- 회원가입
- 관리자 승인
- 사용자 포트폴리오 조회

## 실행

```bash
docker compose up -d --build
```

## 접속

- User: http://SERVER_IP:8000
- Admin: http://SERVER_IP:8000/admin

## 기본 관리자 계정

- Email: admin@apex.local
- Password: ChangeMe123!

운영 전 반드시 `docker-compose.yml`에서 비밀번호와 SECRET_KEY를 변경하세요.
