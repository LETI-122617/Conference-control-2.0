FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir grpcio protobuf redis pygnmi
COPY gnmi_server.py .
EXPOSE 9339
CMD ["python", "-u", "gnmi_server.py"]