FROM ghcr.io/pushikoo/plugin-base:py3.12
COPY . .
ARG PLUGIN_VERSION=0.0.0+local
RUN SETUPTOOLS_SCM_PRETEND_VERSION="$PLUGIN_VERSION" pip install --no-cache-dir .
CMD ["uvicorn", "pushikoo_processer_re.main:app", "--host", "0.0.0.0", "--port", "8000"]
