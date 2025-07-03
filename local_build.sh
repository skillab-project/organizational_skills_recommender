#!/bin/bash

# Create keycloak-react network
# docker network create keycloak-react-network

# Remove running container
docker stop organizational-skills-recommender
docker rm -f organizational-skills-recommender

# Delete image
docker image rm -f organizational-skills-recommender-image

# Build image
docker build -t organizational-skills-recommender .

# # Run container
# docker run -it organizational-skills-recommender /bin/bash

#RUN CONTAINER. To mount the Data dir (mounts it outside the container)
docker run -v ~/temp/Data:/organizational_skills_recommender/Data -it  organizational-skills-recommender /bin/bash



# docker run -d -p 8080:8080 --name keycloak-container --network keycloak-react-network  keycloak-image start-dev

# Run container
# docker run -d -p 8080:8080 --name organizational-skills-recommender-container --network keycloak-react-network -v ./realm-export.json:/opt/keycloak/data/import/realm-export.json keycloak-image start-dev --import-realm



# --import-realm imports the configuration file mounted: /opt/keycloak/data/import/realm-export.json
# ./realms:/opt/keycloak/data/import:z mounts the volume to the directory where Keycloak stores its data

# Display container logs
# docker logs -f keycloak-container

