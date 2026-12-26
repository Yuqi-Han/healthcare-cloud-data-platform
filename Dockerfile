FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt duckdb==1.4.3 fastapi httpx "psycopg[binary]"
COPY benchmark.json *.py *.txt template.html ./
COPY contracts ./contracts
COPY aws ./aws
COPY sql ./sql
CMD ["sh","-ec","python pipeline.py && python verify.py && python advanced.py"]
