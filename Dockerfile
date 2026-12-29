FROM node:22-alpine AS web-builder
WORKDIR /app/web

COPY web/package*.json ./
RUN npm ci

COPY web/ ./
ARG VITE_SUPABASE_URL
ARG VITE_SUPABASE_ANON_KEY
ARG VITE_API_BASE_URL=
ENV VITE_SUPABASE_URL=$VITE_SUPABASE_URL
ENV VITE_SUPABASE_ANON_KEY=$VITE_SUPABASE_ANON_KEY
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL

RUN npm run build

# Use a fixed Debian release instead of the volatile Debian testing image.
# This avoids Playwright install failures caused by deprecated font packages in the trixie default.
FROM python:3.12-slim-bookworm

# Keep Python output unbuffered and avoid interactive apt prompts in production builds.
ENV PYTHONUNBUFFERED=1 \
    DEBIAN_FRONTEND=noninteractive \
    PORT=10000 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

WORKDIR /app

# Install the Linux system libraries required by Chromium in headless mode.
# We intentionally avoid Playwright's `--with-deps` path because we are providing the OS dependencies ourselves.
RUN apt-get update && apt-get install -y --no-install-recommends \
    libnss3 \
    libatk1.0-0 \
    libatk-bridge2.0-0 \
    libcups2 \
    libdrm2 \
    libxkbcommon0 \
    libxcomposite1 \
    libxdamage1 \
    libxfixes3 \
    libxrandr2 \
    libgbm1 \
    libasound2 \
    libpango-1.0-0 \
    libcairo2 \
    libx11-6 \
    libxi6 \
    libxext6 \
    libxshmfence1 \
    libgtk-3-0 \
    fonts-liberation \
    wget \
    ca-certificates \
    libatomic1 \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies separately from browser installation for a cleaner, reproducible image build.
COPY requirements.txt ./
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# Bake the reranker model into the image so requests never download it.
ENV RAG_RERANK_CACHE=/opt/flashrank
RUN python -c "from flashrank import Ranker; Ranker(model_name='ms-marco-MiniLM-L-12-v2', cache_dir='/opt/flashrank'); Ranker(model_name='ms-marco-TinyBERT-L-2-v2', cache_dir='/opt/flashrank')" \
    && chmod -R a+rX /opt/flashrank

# Install the Chromium browser binary without Playwright's apt-based dependency bootstrap.
# This keeps the setup compatible with the manually provisioned Debian bookworm libraries above.
RUN python -m playwright install chromium

# Optional: Postgres driver for the standalone (BINTU_DATABASE_URL) stack.
# Off by default so the Render image is unchanged.
ARG INSTALL_STANDALONE=false
ENV BINTU_EMBEDDING_CACHE_DIR=/opt/fastembed
RUN if [ "$INSTALL_STANDALONE" = "true" ]; then \
        pip install --no-cache-dir "psycopg[binary,pool]>=3.2" "fastembed==0.9.1" \
        && python -c "import os; from fastembed import TextEmbedding; TextEmbedding('BAAI/bge-small-en-v1.5', cache_dir=os.environ['BINTU_EMBEDDING_CACHE_DIR'])" \
        && chmod -R a+rX /opt/fastembed; \
    fi

# Copy the application source after the dependency and browser steps are complete.
COPY . .
COPY --from=web-builder /app/web/dist ./web/dist

# Run as an unprivileged user; the app only reads from /app at runtime.
RUN useradd --system --uid 10001 --create-home bintu
USER bintu

# Document the default HTTP port; runtime PORT controls the listener.
EXPOSE 10000

# Start the API with Uvicorn in production mode.
CMD ["sh", "-c", "exec uvicorn main:app --host 0.0.0.0 --port \"${PORT:-10000}\" --no-access-log"]
