FROM python:3.12-alpine
WORKDIR /srv
COPY app/ .
ARG GIT_SHA=local
ENV GIT_SHA=$GIT_SHA
USER 65534
EXPOSE 8000
CMD ["python", "server.py"]
