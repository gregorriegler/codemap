import sys
sys.path.insert(0, "skills/codemap/scripts")  # run from the repo root
from draw import Book, removed, added

book = Book(root="../simple-agent/simple_agent")
PAGES = [
    ("Today", "Six places name the event classes one by one."),
    ("Step 1: bus also calls base-class handlers", "A handler subscribed to AgentEvent now receives every event. Nothing else changes yet."),
    ("Step 2: logging subscribes once", "The logger subscribes to AgentEvent. Its list of 12 names goes away."),
    ("Step 3: each event says if it is saved", "Persistence subscribes once and asks the event. Its list of 14 names goes away."),
    ("Step 4: serializer reads the fields", "to_dict and from_dict work from the dataclass fields. Two lists of 15 names go away."),
    ("Step 5: UI subscribes once", "The UI forwards every event. Its list of 17 names goes away."),
    ("Target", "events.py is the one list. Only the tab drawing still names events, because it draws each one differently."),
]
NEW_PUBLISH = """
def publish(self, event: AgentEvent) -> None:
    for event_type in type(event).__mro__:
        for handler in list(self._handlers.get(event_type, [])):
            handler(event)
"""
PUBLISH_DIFF = """
def publish(self, event: AgentEvent) -> None:
    event_type = type(event)
    for handler in list(self._handlers.get(event_type, [])):
        handler(event)
    for event_type in type(event).__mro__:
        for handler in list(self._handlers.get(event_type, [])):
            handler(event)
"""
NOTES = {
    2: "To decide: today 6 events are not logged. After this step all 18 are.",
    3: "14 of 18 events get  persisted = True.  The other 4 stay unsaved, as today.",
    4: "Fields that are objects (AgentId, ToolCall, ToolResult) need one converter per type, not per event.\nThe 3 events that cannot be serialized today become serializable.",
    5: "Today the UI receives 17 of 18 events. After this step it receives all 18 and AgentTabs ignores what it does not draw.",
}
for i, (title, sub) in enumerate(PAGES):
    step = i if 1 <= i <= 5 else None          # which step this page shows, if any
    done = lambda k: i > k or i == 6           # is step k finished before this page?
    p = book.page(title, sub)
    def role(k, old, new):                     # the role line of a box that step k changes
        return [removed(old), added(new)] if i == k else (new if i > k else old)
    app = p.area("Application", note="simple_agent/application")
    events = p.box("events.py", ["18 event classes", added("each says if it is saved") if i == 3 else ("each says if it is saved" if i > 3 else "")], inside=app, width=340)
    ser = p.box("EventSerializer", role(4, "to_dict and from_dict each name 15 events", "reads the fields of the dataclass"), inside=app, width=300)
    if i == 0:
        bus = p.code("SimpleEventBus.publish()", "calls handlers of the exact class only", "application/event_bus.py", (31, 34), inside=app, mark=(32,), width=560)
    elif i == 1:
        bus = p.code("SimpleEventBus.publish()", "also calls handlers of base classes (proposed)", text=PUBLISH_DIFF, inside=app, width=560,
                     removed=(2, 3, 4), added=(5, 6, 7))
    else:
        bus = p.code("SimpleEventBus.publish()", "also calls handlers of base classes", text=NEW_PUBLISH, inside=app, width=560)
    p.new_row()
    inf = p.area("Infrastructure", note="simple_agent/infrastructure")
    tabs = p.box("AgentTabs.handle_event()", "draws each event in the agent's tab", inside=inf, width=280)
    ui = p.box("subscribe_events(): UI", role(5, "subscribes 17 event classes", "subscribes once to AgentEvent"), inside=inf, width=280)
    save = p.box("subscribe_persistence()", role(3, "subscribes 14 event classes", "subscribes once, asks event.persisted"), inside=inf, width=280)
    log = p.box("subscribe_events(): logging", role(2, "subscribes 12 event classes", "subscribes once to AgentEvent"), inside=inf, width=280)
    # the arrows that this refactoring is about: who names the event classes
    for k, box, label in ((2, log, "names 12 of 18"), (3, save, "names 14 of 18"), (4, ser, "names 15 of 18, twice"), (5, ui, "names 17 of 18")):
        if not done(k):
            p.arrow(box, events, label, "depends", status="removed" if step == k else None)
    p.arrow(tabs, events, "names 17 of 18", "depends")
    if step in NOTES:
        p.new_row()
        p.note(NOTES[step])
book.save("/tmp/plan.drawio")
