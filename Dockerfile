FROM python:3.13-alpine
WORKDIR /app
RUN pip install --upgrade requests flask
COPY app.py .
EXPOSE 5000
CMD ["python", "app.py"]
