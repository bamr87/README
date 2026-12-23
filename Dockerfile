# syntax=docker/dockerfile:1
# README context engine — one image, two targets (INFRA.md § Containers).
#
#   engine  python3 -m scripts.context_engine <command>  (collect, build, query, survey, eval, …)
#           and python3 mcp/server.py (stdio MCP)
#   site    mkdocs serve over the corpus, with the brain_site hook
#
# The image carries the toolchain, never the code or the corpus: docker-compose.yml
# bind-mounts the checkout at /work, so a container runs the branch you are on and
# writes its outputs into your working tree, exactly as running the commands on the
# host would. Build: docker compose build   (or: docker build --target engine .)

# Python follows the fleet pin (_data/fleet.yml `images.python` in the hub).
ARG PYTHON_VERSION=3.14

FROM python:${PYTHON_VERSION}-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
# git: collect and survey clone the fleet. ca-certificates: HTTPS to GitHub and AI providers.
RUN apt-get update \
 && apt-get install -y --no-install-recommends git ca-certificates \
 && rm -rf /var/lib/apt/lists/* \
 # The checkout is bind-mounted and may be owned by another uid than the container's.
 && git config --system --add safe.directory '*' \
 && useradd --create-home --uid 1000 engine
WORKDIR /work

FROM base AS engine
COPY requirements.txt /tmp/requirements.txt
RUN pip install -r /tmp/requirements.txt
USER engine
ENTRYPOINT ["python3", "-m", "scripts.context_engine"]
CMD ["status"]

FROM engine AS site
USER root
COPY requirements-docs.txt /tmp/requirements-docs.txt
RUN pip install -r /tmp/requirements-docs.txt
USER engine
EXPOSE 8000
ENTRYPOINT ["mkdocs"]
CMD ["serve", "--dev-addr", "0.0.0.0:8000"]
