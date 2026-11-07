from fastapi import FastAPI
from graph import run
from database import get_papers


app = FastAPI()

@app.get("/run")
def get():
    return {
        "status": run().get("report")
    }


@app.get("/papers")
def _get_papers():
    retrievd = get_papers()
    return {
        "papers": retrievd 
    }