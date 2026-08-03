import json
import queue
import time
from django.http import StreamingHttpResponse

class EventBroadcaster:
    """Thread-safe event broadcaster for Server-Sent Events (SSE)."""
    def __init__(self):
        self.listeners = []

    def add_listener(self):
        q = queue.Queue(maxsize=50)
        self.listeners.append(q)
        return q

    def remove_listener(self, q):
        if q in self.listeners:
            self.listeners.remove(q)

    def broadcast(self, event_type, data):
        message = {
            "type": event_type,
            "data": data,
            "timestamp": time.time()
        }
        dead_listeners = []
        for q in list(self.listeners):
            try:
                q.put_nowait(message)
            except queue.Full:
                dead_listeners.append(q)
        for q in dead_listeners:
            self.remove_listener(q)

broadcaster = EventBroadcaster()

def sse_stream(request):
    """View handling SSE connections for real-time updates."""
    q = broadcaster.add_listener()

    def stream():
        # Send initial connection ping
        yield f"data: {json.dumps({'type': 'ping', 'message': 'connected'})}\n\n"
        try:
            while True:
                try:
                    msg = q.get(timeout=25)
                    yield f"data: {json.dumps(msg)}\n\n"
                except queue.Empty:
                    # Keep-alive heartbeat
                    yield f"data: {json.dumps({'type': 'heartbeat'})}\n\n"
        finally:
            broadcaster.remove_listener(q)

    response = StreamingHttpResponse(stream(), content_type="text/event-stream")
    response["Cache-Control"] = "no-cache"
    response["X-Accel-Buffering"] = "no"
    return response
