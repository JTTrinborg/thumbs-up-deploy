FROM python:3.12-alpine

WORKDIR /srv
COPY app/ .
ARG GIT_SHA=local
ENV GIT_SHA=${GIT_SHA}
USER nobody:nogroup
CMD ["python", "server.py"]