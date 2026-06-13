# flask-docker-example

AWS Secrets Manager(`RDS_SECRET_ARN`)에서 RDS(PostgreSQL) 접속 정보를 읽어, 테스트용 게시판 API를 제공하는 Flask 앱입니다.

## Environment Variables

- `RDS_SECRET_ARN` (required): Terraform이 ECS Task Definition에 주입한 Secrets Manager ARN
- `AWS_REGION` (optional): 시크릿이 있는 AWS 리전 (미지정 시 `ap-northeast-2`)

## Secrets Manager JSON format

다음 키를 포함해야 합니다.

```json
{
  "engine": "postgres",
  "host": "...",
  "port": 5432,
  "username": "...",
  "password": "...",
  "database": "..."
}
```

앱은 `host`, `port`, `username`, `password`, `database` 키를 사용합니다.

## IAM / Network requirements

- ECS Task Role 권한
  - `secretsmanager:GetSecretValue` on `RDS_SECRET_ARN`
- 네트워크
  - ECS Task가 RDS endpoint로 접근 가능해야 함(Security Group/Subnet/Route)

## Table initialization

앱 시작 시 아래 SQL을 실행하여 테이블이 없으면 최초 1회 생성합니다.

- `CREATE TABLE IF NOT EXISTS posts (...)`

## API

### `GET /api/check`
기본 헬스 체크 및 요청 IP/헤더 확인.

### `POST /api/posts`
게시글 생성.

Request body:

```json
{
  "message": "hello from api"
}
```

Response (`201`):

```json
{
  "id": 1,
  "message": "hello from api",
  "author_ip": "1.2.3.4",
  "headers": {"...": "..."},
  "created_at": "2026-05-11T00:00:00+00:00"
}
```

### `GET /api/posts?limit=50`
최신순 게시글 목록 조회(기본 50, 최대 200).

## Local run

```bash
pip install -r requirements.txt
export AWS_REGION=ap-northeast-2
export RDS_SECRET_ARN=arn:aws:secretsmanager:...
python3 app.py
```

## Quick test (curl)

```bash
curl -s http://localhost:7777/api/check

curl -s -X POST http://localhost:7777/api/posts \
  -H 'Content-Type: application/json' \
  -H 'X-Forwarded-For: 203.0.113.10' \
  -d '{"message":"first post"}'

curl -s http://localhost:7777/api/posts?limit=10
```
