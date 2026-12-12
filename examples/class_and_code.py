import sys
sys.path.insert(0, "skills/codemap/scripts")  # run from the repo root
from draw import Picture
p = Picture("simple-agent: who stores an event", "Class boxes for the structure, real code where the behavior is.",
            root="../simple-agent")
app = p.area("Application", note="simple_agent/application")
ebus = p.cls("EventBus", [], ["+ subscribe(event_type, handler)", "+ unsubscribe(event_type, handler)", "+ publish(event: AgentEvent)"], inside=app, stereotype="protocol")
estore = p.cls("EventStore", [], ["+ persist(event: AgentEvent)", "+ load_events(agent_id): list[AgentEvent]", "+ load_all_events(): list[AgentEvent]"], inside=app, stereotype="protocol")
ser = p.cls("EventSerializer", [], ["+ to_dict(event): dict", "+ from_dict(data): AgentEvent"], inside=app)
p.new_row()
sbus = p.code("SimpleEventBus.publish()", "delivers an event to its handlers", "simple_agent/application/event_bus.py", (31, 34), mark=(32,))
inf = p.area("Infrastructure", note="simple_agent/infrastructure")
fstore = p.code("FileEventStore.persist()", "appends events to a file", "simple_agent/infrastructure/file_event_store.py", (27, 35), inside=inf, focus="EventSerializer")
p.arrow(sbus, ebus, "", "inherits")
p.arrow(fstore, estore, "", "implements")
p.arrow(fstore, ser, "to_dict(event)", "depends")
p.arrow(sbus, fstore, "handler(event)", "uses")
p.save("/tmp/combo.drawio")
