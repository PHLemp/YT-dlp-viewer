from src.pacing import FAST, SLOW, AdaptivePacer


def _pacer(total, **kw):
    params = dict(burst=4, calm=2, recovery=3, cooldown=60, max_downgrades=2)
    params.update(kw)
    return AdaptivePacer(total, **params)


def _plan(pacer):
    """Run the pacer to the end assuming every chunk completes without slowdown."""
    chunks = []
    while (chunk := pacer.next_chunk()) is not None:
        chunks.append((chunk.pace, chunk.start, chunk.end))
        pacer.report(chunk)
    return chunks


def test_bursts_alternate_with_calm_chunks():
    assert _plan(_pacer(13)) == [
        (FAST, 1, 4), (SLOW, 5, 6), (FAST, 7, 10), (SLOW, 11, 12), (FAST, 13, 13),
    ]


def test_slowdown_retries_item_after_cooldown_then_recovers():
    pacer = _pacer(20)
    burst = pacer.next_chunk()
    pacer.report(burst, stopped_at=3)
    calm = pacer.next_chunk()
    assert (calm.pace, calm.start, calm.end, calm.pause_before) == (SLOW, 3, 5, 60)
    pacer.report(calm)
    assert pacer.next_chunk().pace == FAST


def test_slowdown_during_calm_phase_restarts_recovery():
    pacer = _pacer(20)
    pacer.report(pacer.next_chunk(), stopped_at=1)   # -> slow, recovery 3
    chunk = pacer.next_chunk()
    pacer.report(chunk, slowed=True)                 # still pushing back: recovery restarts
    chunk = pacer.next_chunk()
    assert (chunk.pace, chunk.start, chunk.end, chunk.pause_before) == (SLOW, 4, 6, 0)


def test_stays_calm_after_max_downgrades():
    pacer = _pacer(30, max_downgrades=2)
    pacer.report(pacer.next_chunk(), stopped_at=2)
    pacer.report(pacer.next_chunk())                 # recovery done -> fast again
    pacer.report(pacer.next_chunk(), stopped_at=6)   # second downgrade
    chunk = pacer.next_chunk()
    assert (chunk.pace, chunk.start, chunk.end) == (SLOW, 6, 30)
