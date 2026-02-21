from fastapi import FastAPI

app = FastAPI(
    title="IT ServiceDesk API",
    version="0.1.0",
    description="AI-Powered IT ServiceDesk SaaS",
)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "version": "0.1.0"}
