FROM python:3.8.15

ENV INSTALL_PATH /organizational_skills_recommender
RUN mkdir -p ${INSTALL_PATH}
WORKDIR ${INSTALL_PATH}

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
EXPOSE 8002 8003