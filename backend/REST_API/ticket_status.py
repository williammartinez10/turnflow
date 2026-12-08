import asyncio
from threading import Lock

# Track Customer pages listening for ticket status changes.
_listeners = {}
_lock = Lock()


def subscribe(queue_code, ticket_id):
    key = (queue_code, ticket_id)
    event = asyncio.Queue()
    loop = asyncio.get_running_loop()

    with _lock:
        _listeners.setdefault(key, set()).add((loop, event))

    return event


def unsubscribe(queue_code, ticket_id, event):
    key = (queue_code, ticket_id)

    with _lock:
        listeners = _listeners.get(key, set())

        for listener in list(listeners):
            if listener[1] is event:
                listeners.discard(listener)

        if not listeners:
            _listeners.pop(key, None)


# Notify connected Customer pages of their final status.
def notify_status(queue_code, ticket_id, status):
    key = (queue_code, ticket_id)

    with _lock:
        listeners = list(_listeners.get(key, set()))

    for loop, event in listeners:
        try:
            loop.call_soon_threadsafe(event.put_nowait, status)
        except RuntimeError:
            # The listener's event loop has already closed.
            continue


def notify_completed(queue_code, ticket_id):
    notify_status(queue_code, ticket_id, "completed")


def notify_no_show(queue_code, ticket_id):
    notify_status(queue_code, ticket_id, "no_show")

# Notifies Customers whose tickets were canceled by administrative actions.
def notify_canceled(queue_code, ticket_id):
    notify_status(queue_code, ticket_id, "canceled")