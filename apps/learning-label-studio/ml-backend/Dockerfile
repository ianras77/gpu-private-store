FROM heartexlabs/label-studio-ml-backend:llm-master@sha256:a11941d9d0813f34ec9f849518f7c5d0ead38004c35f3bb74cfc2dcf73211f15

COPY patch_model.py /tmp/patch_model.py
RUN python /tmp/patch_model.py && rm /tmp/patch_model.py

ENV OPENAI_MAX_TOKENS=512
