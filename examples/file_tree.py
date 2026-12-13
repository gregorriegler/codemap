import sys
sys.path.insert(0, "skills/codemap/scripts")  # run from the repo root
from draw import Picture
p = Picture("simple-agent: where the event code lives", "A few folders and files, enough to show the layout.",
            root="../simple-agent")
SHOW = ["main.py", "agents/", "tools/",
        "application/agent.py", "application/events.py", "application/event_bus.py",
        "application/event_serializer.py", "application/event_store.py",
        "infrastructure/event_logger.py", "infrastructure/file_event_store.py", "infrastructure/subscribe_events.py",
        "infrastructure/claude/", "infrastructure/openai/",
        "infrastructure/textual/textual_app.py", "infrastructure/textual/widgets/agent_tabs.py"]
today = p.tree("Today", "simple_agent", path="simple_agent", show=SHOW, focus=r"event")
target = p.tree("An idea", "event code in a package of its own", path="simple_agent", show=SHOW, focus=r"event",
                added=["application/events/", "application/events/events.py", "application/events/bus.py",
                     "application/events/serializer.py", "application/events/store.py"],
                removed=["application/events.py", "application/event_bus.py", "application/event_serializer.py", "application/event_store.py"])
p.arrow(today, target, "move", "uses")
p.save("/tmp/tree.drawio")
