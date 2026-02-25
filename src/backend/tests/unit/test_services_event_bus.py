import pytest
import asyncio
from src.backend.services import event_bus

def test_event_bus_lifecycle():
    # Setup
    job_id = "job-testing-123"
    
    # Subscribe 1
    q1 = event_bus.subscribe(job_id)
    assert isinstance(q1, asyncio.Queue)
    assert len(event_bus._subscribers[job_id]) == 1
    
    # Subscribe 2
    q2 = event_bus.subscribe(job_id)
    assert len(event_bus._subscribers[job_id]) == 2
    
    # Publish Event
    event_bus.publish(job_id, {"status": "running"})
    
    # Pull from both queues mimicking parallel connections securely!
    event1 = q1.get_nowait()
    event2 = q2.get_nowait()
    assert event1 == {"status": "running"}
    assert event2 == {"status": "running"}
    
    # Unsubscribe q1
    event_bus.unsubscribe(job_id, q1)
    assert len(event_bus._subscribers[job_id]) == 1
    
    # Publish Event 2
    event_bus.publish(job_id, {"status": "done"})
    event3 = q2.get_nowait()
    assert event3 == {"status": "done"}
    assert q1.empty()
    
    # Cleanup Entire Job
    event_bus.cleanup(job_id)
    assert job_id not in event_bus._subscribers
    
def test_event_bus_missing_job_actions():
    # Does not crash when acting on missing job_id
    q = asyncio.Queue()
    event_bus.unsubscribe("unknown-id", q)
    event_bus.publish("unknown-id", {"status": "test"})
    event_bus.cleanup("unknown-id")
