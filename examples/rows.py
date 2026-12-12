import sys
sys.path.insert(0, "skills/codemap/scripts")  # run from the repo root
from draw import Picture
p = Picture("simple-agent: from files to code", "Arrows start at one file and end at one line.",
            root="../simple-agent")
tree = p.tree("Where it lives", "simple_agent", path="simple_agent", focus=r"event", show=[
    "main.py", "application/agent.py", "application/event_bus.py", "application/event_serializer.py",
    "infrastructure/file_event_store.py", "infrastructure/textual/"])
col = p.area("What is in those files", direction="column")
bus = p.code("SimpleEventBus.publish()", "delivers an event to its handlers", "simple_agent/application/event_bus.py", (31, 34), inside=col)
ser = p.cls("EventSerializer", [], ["+ to_dict(event): dict", "+ from_dict(data): AgentEvent"], inside=col)
store = p.code("FileEventStore.persist()", "appends events to a file", "simple_agent/infrastructure/file_event_store.py", (27, 35), inside=col, focus="EventSerializer")
p.arrow(tree.line("application/event_bus.py"), bus, "contains", "line")
p.arrow(tree.line("infrastructure/file_event_store.py"), store, "contains", "line")
p.arrow(tree.line("application/event_serializer.py"), ser, "contains", "line")
p.arrow(bus.line(34), store, "calls", "uses")
p.arrow(store.line(30), ser, "uses", "depends")
p.save("/tmp/rows.drawio")
