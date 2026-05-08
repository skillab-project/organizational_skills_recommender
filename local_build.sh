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

# docker run -v [full/path/to/external/dir]:[full/path/to/dir/inside/the/container] -it  organizational-skills-recommender /bin/bash
# docker run -v ~/temp/Data:/organizational_skills_recommender/Data -it  organizational-skills-recommender /bin/bash

docker run -d --name organizational-skills-recommender-container -p 8012:8012 organizational-skills-recommender






# --import-realm imports the configuration file mounted: /opt/keycloak/data/import/realm-export.json
# ./realms:/opt/keycloak/data/import:z mounts the volume to the directory where Keycloak stores its data

# Display container logs
# docker logs -f keycloak-container

