"""A refactoring as a flip book: from "any function can be a handler" to a named
EventHandler, in small steps that each leave the system working.

Page 0 shows today and points at the problem in orange. Every step page shows its
whole change like a code diff: red lines are removed, green lines are added."""
import sys
sys.path.insert(0, "skills/codemap/scripts")  # run from the repo root
from draw import Book, removed, added
b = Book(root="../simple-agent")
PAGES = [
 ("0 Today", "Orange shows what we are talking about. Nothing changes on this page."),
 ("1 Subscribe once", "The bus takes a list of event types. Each handler is subscribed in one line."),
 ("2 Add EventHandler", "The protocol exists. The bus accepts both functions and handlers, so nothing breaks."),
 ("3 First handler class", "StoreEvents is the first real handler. Everything else is untouched."),
 ("4 Convert the rest", "One subscriber per commit becomes a handler class."),
 ("5 Handlers only", "No function is left, so the bus stops accepting them."),
 ("Target", "Every handler has a name and says that it is a handler."),
]
for i, (title, sub) in enumerate(PAGES):
    p = b.page(title, sub)
    def ch(*steps):
        """Lines for a text that changes over the steps: (step, text) pairs, text None means gone."""
        prev = cur = None
        at = -1
        for k, text in steps:
            if k <= i:
                prev, cur, at = cur, text, k
        if at == i and i > 0:
            return ([removed(prev)] if prev else []) + ([added(cur)] if cur else [])
        return [cur] if cur else []
    app = p.area("Application", note="simple_agent/application")
    ebus = p.cls("EventBus", [], ch((0, "+ subscribe(event_type, handler: Callable)"), (1, "+ subscribe_all(event_types, handler: Callable)"),
                                    (2, "+ subscribe_all(event_types, handler: EventHandler | Callable)"), (5, "+ subscribe_all(event_types, handler: EventHandler)"))
                 + ["+ publish(event: AgentEvent)"], inside=app, stereotype="protocol")
    sbus = p.cls("SimpleEventBus", ch((0, "- handlers: dict[type, list[Callable]]"), (2, "- handlers: dict[type, list[EventHandler]]")),
                 ch((0, "+ subscribe(event_type, handler)"), (1, "+ subscribe_all(event_types, handler)")) + ["+ publish(event)"]
                 + ch((2, "- wrap(function): EventHandler"), (5, None)), inside=app)
    handler = p.cls("EventHandler", [], ["+ handle(event: AgentEvent)"], inside=app, stereotype="protocol") if i >= 2 else None
    estore = p.cls("EventStore", [], ["+ persist(event: AgentEvent)"], inside=app, stereotype="protocol")
    p.new_row()
    inf = p.area("Infrastructure", note="simple_agent/infrastructure")
    wire = p.cls("subscribe_persistence()", [], ch((0, "14 lines: event_bus.subscribe(SomeEvent, event_store.persist)"),
                                                   (1, "event_bus.subscribe_all(SAVED_EVENTS, event_store.persist)"),
                                                   (3, "event_bus.subscribe_all(SAVED_EVENTS, StoreEvents(event_store))")), inside=inf)
    others = p.box("other subscribers", ch((0, "40 more subscribe lines, functions and methods"), (1, "one subscribe_all line each, functions and methods"),
                                           (4, "one subscribe_all line each, handler classes")), inside=inf)
    se = p.cls("StoreEvents", ["- store: EventStore"], ["+ handle(event)"], inside=inf) if i >= 3 else None
    fstore = p.cls("FileEventStore", [], ["+ persist(event: AgentEvent)"], inside=inf)
    if i == 2: p.mark(handler, "added")
    if i == 3: p.mark(se, "added")
    if i == 0: p.mark(wire, "look")
    p.arrow(sbus, ebus, "", "implements")
    p.arrow(fstore, estore, "", "implements")
    p.arrow(wire, ebus, "subscribes", "uses")
    p.arrow(others, ebus, "subscribe", "uses")
    if i <= 3:
        p.arrow(sbus, fstore, "calls persist as a handler, at run time", "depends", status={0: "look", 3: "removed"}.get(i))
    if handler:
        p.arrow(sbus, handler, "handle(event)", "uses", status="added" if i == 2 else None)
    if se:
        p.arrow(se, handler, "", "implements", status="added" if i == 3 else None)
        p.arrow(se, estore, "persist(event)", "uses", status="added" if i == 3 else None)
    if i >= 4:
        p.arrow(others, handler, "", "implements", status="added" if i == 4 else None)
    if i == 0:
        p.new_row()
        p.note("Two things to look at. Nothing in the code says that persist() is an event handler, it only fits.\nAnd the same handler is subscribed again and again, once per event type.", color="#bc4c00")
b.save("/tmp/plan.drawio")
