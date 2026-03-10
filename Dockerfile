FROM python:3.8.15

ENV INSTALL_PATH /organizational_skills_recommender
RUN mkdir -p ${INSTALL_PATH}
WORKDIR ${INSTALL_PATH}

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
EXPOSE 8012

ENV TRACKER_API_URL=https://skillab-tracker.csd.auth.gr/api
ENV TRACKER_USERNAME=test_username
ENV TRACKER_PASSWORD=test_password
ENV ANALYSIS_MAX_WORKERS=3

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8012"]
