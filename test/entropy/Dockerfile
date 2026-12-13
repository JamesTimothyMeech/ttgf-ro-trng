# NIST SP 800-90B entropy assessment tool (ea_non_iid, ea_iid), pinned to a known commit.
#   docker build -t sp800-90b test/entropy
FROM ubuntu:24.04
RUN apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends \
    ca-certificates git g++ make libbz2-dev libdivsufsort-dev libjsoncpp-dev libssl-dev \
    libmpfr-dev libgmp-dev > /dev/null
RUN git clone -q https://github.com/usnistgov/SP800-90B_EntropyAssessment.git /src \
 && git -C /src checkout -q 87c104d \
 && make -C /src/cpp -j8 non_iid iid > /dev/null \
 && cp /src/cpp/ea_non_iid /src/cpp/ea_iid /usr/local/bin/
WORKDIR /data
