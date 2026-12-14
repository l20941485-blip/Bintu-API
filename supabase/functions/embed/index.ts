import "jsr:@supabase/functions-js/edge-runtime.d.ts";

const MAX_TEXTS = 4;
const MAX_CHARS = 2000;
const session = new Supabase.ai.Session("gte-small");

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

Deno.serve(async (req: Request) => {
  if (req.method !== "POST") {
    return json({ error: "method_not_allowed" }, 405);
  }
  let body: { texts?: unknown };
  try {
    body = await req.json();
  } catch {
    return json({ error: "invalid_json" }, 400);
  }
  const texts = body.texts;
  if (
    !Array.isArray(texts) ||
    texts.length === 0 ||
    texts.length > MAX_TEXTS ||
    !texts.every((t) => typeof t === "string" && t.length > 0 && t.length <= MAX_CHARS)
  ) {
    return json({ error: "invalid_texts", max_texts: MAX_TEXTS, max_chars: MAX_CHARS }, 400);
  }
  const started = performance.now();
  const embeddings: number[][] = [];
  for (const text of texts as string[]) {
    const output = await session.run(text, { mean_pool: true, normalize: true });
    embeddings.push(Array.from(output as ArrayLike<number>));
  }
  const server_ms = Math.round(performance.now() - started);
  return json({ model: "gte-small", dimensions: embeddings[0].length, server_ms, embeddings });
});
