FROM python:3.11-slim AS runtime-base

ENV INSTALL_PATH=/organizational_skills_recommender \
	PYTHONDONTWRITEBYTECODE=1 \
	PIP_NO_CACHE_DIR=1
WORKDIR ${INSTALL_PATH}

COPY requirements-runtime.txt .
RUN python -m pip install --upgrade pip \
	&& python -m pip install --no-compile -r requirements-runtime.txt \
	&& find /usr/local/lib/python3.11/site-packages -type d \
		\( -name tests -o -name test \) -prune -exec rm -rf '{}' +

COPY . .

FROM runtime-base AS test
COPY requirements-test.txt .
RUN python -m pip install --no-compile -r requirements-test.txt

FROM test AS development
COPY requirements-development.txt .
RUN python -m pip install --no-compile -r requirements-development.txt

FROM python:3.11-alpine AS production

ENV INSTALL_PATH=/organizational_skills_recommender \
	PYTHONDONTWRITEBYTECODE=1 \
	PIP_NO_CACHE_DIR=1
WORKDIR ${INSTALL_PATH}

COPY requirements-runtime.txt .
RUN python -m pip install --upgrade pip \
	&& python -m pip install --no-compile -r requirements-runtime.txt \
	&& find /usr/local/lib/python3.11/site-packages -type d \
		\( -name tests -o -name test \) -prune -exec rm -rf '{}' +

COPY main.py analysis.py external_queries.py ./
COPY integration/__init__.py integration/external_queries.py integration/workforce_recommender.py ./integration/
COPY integration/esco_mapping/ ./integration/esco_mapping/

EXPOSE 8012

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8012"]
