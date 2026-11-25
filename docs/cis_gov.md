# CIS / NCBJ infrastructure notes

This page collects the instructions specific to running DataFusion on CIS NCBJ
(`cis.gov.pl`) infrastructure. The rest of the
documentation assumes a generic local or Docker Compose environment.

## Project documentation mirror

Main project documentation is also available on
[zefir.ncbj.gov.pl/dokumentacja](https://zefir.ncbj.gov.pl/dokumentacja).

## Environment file (`.env`)

Copy the template and edit the copy for your environment:

```bash
cp template.env .env
```

Add following to .env file to enable compatibility with cis.gov.pl
```
DB_IMAGE=docker.nexus.services.idea.edu.pl/datafusion/db:latest
PYTHON_IMAGE=docker.nexus.services.idea.edu.pl/library/python:3.12-slim
HTTP_PROXY=172.16.0.67:8443
HTTPS_PROXY=172.16.0.67:8443
NO_PROXY=localhost,127.0.0.0/8,.idea.edu.pl,.cis.gov.pl
```