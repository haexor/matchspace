# The scene service (tools/scene_service.py) alone: Python's standard library, no packages, no graphics card.
FROM python:3.12-slim
COPY tools/scene_service.py /app/scene_service.py
ENV MATCHSPACE_HOST=0.0.0.0 MATCHSPACE_DATA=/data
USER 65534:65534
EXPOSE 8770
CMD ["python3", "-u", "/app/scene_service.py"]
