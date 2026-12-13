import sys
sys.path.insert(0, "skills/codemap/scripts")  # run from the repo root
from draw import Picture
p = Picture("simple-agent: every place that names event classes",
            "Real lines. The same event sits on the same row in every box. A hatched row means the event is not named there.",
            root="../simple-agent/simple_agent")
ev = r"\w+Event\b"
keys = list(p.find("application/events.py", r"^class (\w+Event)\(AgentEvent\)"))
app = p.area("Application", note="simple_agent/application")
inf = p.area("Infrastructure", note="simple_agent/infrastructure")
src = p.aligned("events.py", "defines every event class", keys, "application/events.py", r"^class (\w+Event)\(AgentEvent\)", inside=app, focus=ev)
p.mark(src, "look")
ser = "application/event_serializer.py"
sub = "infrastructure/subscribe_events.py"
places = [
  p.aligned("EventSerializer.to_dict()", "turns an event into JSON", keys, ser, r"isinstance\(event, (\w+Event)\)", lines=(28, 145), inside=app, focus=ev),
  p.aligned("EventSerializer.from_dict()", "reads an event back from JSON", keys, ser, r'== "(\w+Event)"', lines=(146, 400), inside=app, focus=ev),
  p.aligned("subscribe_events(): logging", "decides which events get logged", keys, sub, r"subscribe\((\w+Event), *event_logger\.log_event", inside=inf, focus=ev),
  p.aligned("subscribe_events(): UI", "decides which events reach the UI", keys, sub, r"subscribe\((\w+Event), *_post_domain_event", inside=inf, focus=ev),
  p.aligned("AgentTabs.handle_event()", "draws each event in the agent's tab", keys, "infrastructure/textual/widgets/agent_tabs.py", r"isinstance\(event, (\w+Event)\)", inside=inf, focus=ev),
  p.aligned("subscribe_persistence()", "decides which events are saved", keys, sub, r"subscribe\((\w+Event), *event_store\.persist", inside=inf, focus=ev),
]
for b in places:
    p.arrow(b, src, "names", "depends")
p.save("/tmp/lists.drawio")
