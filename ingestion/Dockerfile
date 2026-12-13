FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY main.py table_config.py ./

ENTRYPOINT ["python", "main.py"]

CMD ["--table", "all"]