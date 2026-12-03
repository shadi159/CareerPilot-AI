
from fastapi import FastAPI


app = FastAPI(
    title="CareerPilot AI",
    description="AI-powered personal career assistant",
    version="0.1.0"
)


@app.get("/")
def root():
    return {
        "message": "Welcome to CareerPilot AI",
        "version": "0.1.0"
    }


@app.get("/api/v1/health")
def health_check():
    return {
        "status": "healthy",
        "service": "CareerPilot AI Backend"
    }
