FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY fetch_mapillary.py pano_convert.py ./

RUN mkdir -p images

ENTRYPOINT ["python", "fetch_mapillary.py"]
