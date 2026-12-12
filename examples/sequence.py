import sys
sys.path.insert(0, "skills/codemap/scripts")  # run from the repo root
from draw import Sequence
s = Sequence("simple-agent: a user prompt gets saved", "What happens after the agent publishes UserPromptedEvent.",
             root="../simple-agent/simple_agent")
agent = s.actor("Agent", "application")
bus = s.actor("SimpleEventBus", "application")
store = s.actor("FileEventStore", "infrastructure")
ser = s.actor("EventSerializer", "application")
log = s.actor("EventLogger", "infrastructure")
s.call(agent, bus, "publish(UserPromptedEvent)")
s.code("Agent", "publishes the event", file="application/agent.py", lines=(152, 155), focus="UserPromptedEvent")
s.call(bus, bus, "look up handlers by type(event)")
s.code("SimpleEventBus.publish()", "delivers an event to its handlers", file="application/event_bus.py", lines=(31, 34), mark=(32,))
s.call(bus, store, "persist(event)")
s.call(store, ser, "to_dict(event)")
s.reply(ser, store, "dict")
s.call(store, store, "append one JSON line to the file")
s.code("FileEventStore.persist()", "appends events to a file", file="infrastructure/file_event_store.py", lines=(27, 35), focus="EventSerializer")
s.reply(store, bus)
s.call(bus, log, "log_event(event)")
s.reply(log, bus)
s.reply(bus, agent)
s.save("/tmp/seq.drawio")
