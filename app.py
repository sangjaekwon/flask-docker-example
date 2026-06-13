import datetime
import json
import os

import boto3
import psycopg2
from flask import Flask, request
from psycopg2.extras import Json, RealDictCursor

app = Flask(__name__)


def get_client_ip():
    x_forwarded_for = request.headers.get("X-Forwarded-For", "")
    if x_forwarded_for:
        return x_forwarded_for.split(",")[0].strip()
    return request.environ.get("HTTP_X_REAL_IP", request.remote_addr)


def get_rds_secret():
    secret_arn = os.getenv("RDS_SECRET_ARN")
    region = os.getenv("AWS_REGION", "ap-northeast-2")

    if not secret_arn:
        raise RuntimeError("RDS_SECRET_ARN environment variable is required")

    client = boto3.client("secretsmanager", region_name=region)
    response = client.get_secret_value(SecretId=secret_arn)
    secret_string = response.get("SecretString")

    if not secret_string:
        raise RuntimeError("SecretString is empty in Secrets Manager response")

    secret = json.loads(secret_string)

    required_keys = ["host", "port", "username", "password", "database"]
    missing = [key for key in required_keys if key not in secret or secret[key] in (None, "")]
    if missing:
        raise RuntimeError(f"Missing required keys in secret: {', '.join(missing)}")

    return secret


def get_db_connection():
    secret = get_rds_secret()
    return psycopg2.connect(
        host=secret["host"],
        port=secret["port"],
        user=secret["username"],
        password=secret["password"],
        dbname=secret["database"],
    )


def init_db():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS posts (
                    id BIGSERIAL PRIMARY KEY,
                    message TEXT NOT NULL,
                    author_ip VARCHAR(64) NOT NULL,
                    headers JSONB NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
                """
            )
        conn.commit()


@app.route('/')
def hello_world():
    return 'Hello World!'


@app.route('/api/check')
def check_status():
    time = datetime.datetime.now()

    remote_addr = request.environ.get('HTTP_X_REAL_IP', request.remote_addr)
    if request.headers.getlist("X-Forwarded-For"):
        remote_addr = request.headers.getlist("X-Forwarded-For")[0]

    return {
        "timestamp": time.timestamp(),
        "my_ip": remote_addr,
        "headers": str(request.headers.__repr__())
    }


@app.route('/api/posts', methods=['POST'])
def create_post():
    payload = request.get_json(silent=True) or {}
    message = payload.get("message", "")

    if not isinstance(message, str) or not message.strip():
        return {"error": "message is required"}, 400

    author_ip = get_client_ip()
    request_headers = dict(request.headers)

    try:
        with get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    """
                    INSERT INTO posts (message, author_ip, headers)
                    VALUES (%s, %s, %s)
                    RETURNING id, message, author_ip, headers, created_at
                    """,
                    (message.strip(), author_ip, Json(request_headers)),
                )
                row = cur.fetchone()
            conn.commit()

        return row, 201
    except Exception as e:
        return {"error": f"failed to create post: {str(e)}"}, 500


@app.route('/api/posts', methods=['GET'])
def list_posts():
    try:
        limit = request.args.get("limit", default=50, type=int)
        if limit is None or limit <= 0:
            limit = 50
        limit = min(limit, 200)

        with get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT id, message, author_ip, headers, created_at
                    FROM posts
                    ORDER BY created_at DESC
                    LIMIT %s
                    """,
                    (limit,),
                )
                rows = cur.fetchall()

        return {"items": rows, "count": len(rows)}
    except Exception as e:
        return {"error": f"failed to list posts: {str(e)}"}, 500


if __name__ == '__main__':
    init_db()
    app.run(host="0.0.0.0", port=7777)
