FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY server.py genie.py evals.py policy.py ./
COPY static ./static
COPY data ./data
RUN mkdir -p /data
ENV DB=/data/twiggy.db SESSION_DB=/data/sessions.db
CMD ["python", "server.py"]
