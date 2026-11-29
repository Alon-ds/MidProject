import os

# ENV defaults to "prod" (fail closed); tests run as dev unless a test overrides it.
os.environ.setdefault("ENV", "dev")
