FROM python:3.9

WORKDIR /app

COPY requirements.txt /app
RUN pip install -r requirements.txt

COPY . /app

ENV TZ Asia/Seoul

EXPOSE 7777
CMD ["python3", "app.py"]