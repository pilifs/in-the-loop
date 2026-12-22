# A clean machine: what a developer usually has, and nothing that the install page should bring.
# Only the project owner authorizes changes to this test. See README.md.
FROM ubuntu:24.04
RUN apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends \
    build-essential ca-certificates curl git > /dev/null
# For the project that is worked on with jj. The page never asks for it. 0.47.0 crashes on Linux.
ADD --checksum=sha256:d4b657f622ee50929c8916466dfa3d6a6c17a0a32b50e7b2c793707ec9ebcad7 \
    https://github.com/jj-vcs/jj/releases/download/v0.47.1/jj-v0.47.1-x86_64-unknown-linux-musl.tar.gz /tmp/jj.tar.gz
RUN tar -xzf /tmp/jj.tar.gz -C /usr/local/bin ./jj
RUN useradd --create-home --shell /bin/bash sam
COPY --chmod=755 projects.sh /usr/local/bin/projects
USER sam
WORKDIR /home/sam
CMD ["sleep", "infinity"]
