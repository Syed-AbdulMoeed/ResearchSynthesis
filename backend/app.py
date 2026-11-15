from fastapi import FastAPI
from graph import run, resume
from database import get_papers_date, get_papers
from datetime import date

app = FastAPI()

@app.get("/run")
def run_graph():
    """Execute the pipeline until the interrupt"""
    thread_id = "test123"
    return run(thread_id)


@app.get("/resume")
def resume_graph(thread_id: str, repeat: bool):
    """Response to the interrupted graph"""
    return resume(thread_id, repeat)


@app.get("/papers_t")
def _get_papers(limit: int = 5): # Change this limit to the latest date later
    retrievd = get_papers(limit)
    return {
        "papers": retrievd 
    }

@app.get("/papers")
def get_papers(start: date, end: date):
    papers = get_papers_date(start, end)
    return {
        "papers": papers
    }