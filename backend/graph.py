from langgraph.graph import StateGraph, MessagesState, START, END
from langgraph.checkpoint.memory import MemorySaver          
from langgraph.types import interrupt, Command               #  interrupt = pause, Command = route / resume
from typing import TypedDict, Literal
from controller import Controller
from database import Paper
from paper_processor import PaperProcessor
from trend_checker import TrendChecker
from trend import get_week_report
from trend_storage import save_weekly_report     # saves the approved digest (trend_storage.py)

class State(TypedDict):
    new_papers: list[Paper]
    found_new: bool = False
    report: str
    week_start: str            # the Monday of the week the report covers (needed to save it)
    input_report: dict         # exactly what the LLM was given (saved with the report)
    saved_report_id: int       # set by the save node
    thread_id: str
    


def search_for_papers(state: State):
    return { "new_papers": Controller(limit=30).get_papers()}


def process_papers(state: State):
    agent = PaperProcessor(state["new_papers"])
    agent.work()
    return {"found_new": True}      


def route_on_papers(state: State):
    if state["new_papers"]:
        return "process"
    return "end"

def search_for_trend(state: State):
    checker = TrendChecker()
    weekly = get_week_report()      # keep what we send, so it can be saved with the answer

    return {"report": checker.find_trends(weekly),
            "week_start": weekly["week_start"],
            "input_report": weekly}


# 
# LangGraph re-runs the node that called interrupt() from its first line. If this node also called the LLM, the LLM would run
# again on every resume. Here the only thing before interrupt() is nothing, so re-running is free.
def review_report(state: State) -> Command[Literal["trend", "save"]]:
    answer = interrupt({"report": state["report"],
                        "question": "Continue, or repeat the trend step?"})
    if answer == "repeat":
        return Command(goto="trend")      # go back: only the trend node runs again, not search/process
    return Command(goto="save")           # "continue": go forward and save the approved report



# Saving a week that already has a report REPLACES it, so a re-run is safe (no duplicates).
def save_report(state: State):
    report_id = save_weekly_report(state["week_start"], state["report"],
                                   state["input_report"])
    return {"saved_report_id": report_id}


graph = StateGraph(State)

graph.add_node("search", search_for_papers)
graph.add_node("process", process_papers)
graph.add_node("trend", search_for_trend)
graph.add_node("review", review_report)      
graph.add_node("save", save_report)         

graph.add_edge(START, "search")

graph.add_conditional_edges(
    "search",
    route_on_papers,
    {
        "process": "process",
        "end": "trend" #END
    }
)

graph.add_edge("process", "trend")
graph.add_edge("trend", "review")            # was ("trend", END)
graph.add_edge("save", END)                  # review -> (repeat: trend | continue: save) -> END

app = graph.compile(checkpointer=MemorySaver())   # a checkpointer is required for interrupt()


def run(thread_id: str):
    # [H] thread_id names this run. A paused run is stored under it, and resuming uses the same id.
    # Interactive: a fresh id each time. For the weekly job use one id per week (e.g. "week-2026-W45").
    
    # Check if a thread is running

    
    config = {"configurable": {"thread_id": thread_id}}
    result = app.invoke({"new_papers": [], "found_new": False}, config)

    if "__interrupt__" in result:
        return {"interrupted": True, "thread_id": thread_id, "report": result["report"]}
    return { "interrupted": False, "thread_id": thread_id, "report": result["report"] }

def resume(thread_id: str, repeat: bool):
    config = {"configurable": {"thread_id": thread_id}}
    result = app.invoke(Command(resume="repeat" if repeat else "continue"), config)
    
    if "__interrupt__" in result:
            return {"interrupted": True, "thread_id": thread_id, "report": result["report"]}
    return { "interrupted": False, "thread_id": thread_id, "report": result["report"]}


    # [I] While the graph is paused, the result contains "__interrupt__". Show it, ask, resume.
    #while "__interrupt__" in result:
    #    print(result["__interrupt__"][0].value["report"])
    
        #choice = input("[c]ontinue or [r]epeat the trend step? ").strip().lower()
        #result = app.invoke(Command(resume="repeat" if choice.startswith("r") else "continue"), config)

    return result




if __name__ == "__main__":
    result = run()
    print(result.get("report"))
    print("saved report id:", result.get("saved_report_id"))