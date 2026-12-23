from app.auth.rate_limit import LoginRateLimiter


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def make_limiter():
    clock = Clock()
    return LoginRateLimiter(max_failures=5, window_seconds=900, clock=clock), clock


def fail(limiter, username, address, times):
    for _ in range(times):
        limiter.record_failure(username, address)


def test_blocked_after_five_failures():
    limiter, _ = make_limiter()

    fail(limiter, "alice", "10.0.0.1", 4)
    assert not limiter.is_blocked("alice", "10.0.0.1")

    fail(limiter, "alice", "10.0.0.1", 1)
    assert limiter.is_blocked("alice", "10.0.0.1")


def test_blocked_per_username_from_any_address():
    limiter, _ = make_limiter()

    for number in range(5):
        limiter.record_failure("alice", f"10.0.0.{number}")

    assert limiter.is_blocked("alice", "10.0.0.99")
    assert not limiter.is_blocked("bob", "10.0.0.99")


def test_blocked_per_address_for_any_username():
    limiter, _ = make_limiter()

    for name in ["a1", "a2", "a3", "a4", "a5"]:
        limiter.record_failure(name, "10.0.0.1")

    assert limiter.is_blocked("someone", "10.0.0.1")
    assert not limiter.is_blocked("someone", "10.0.0.2")


def test_failures_expire_after_the_window():
    limiter, clock = make_limiter()
    fail(limiter, "alice", "10.0.0.1", 5)

    clock.now += 901

    assert not limiter.is_blocked("alice", "10.0.0.1")


def test_success_resets_the_username_but_not_the_address():
    limiter, _ = make_limiter()
    fail(limiter, "alice", "10.0.0.1", 3)

    limiter.record_success("alice")
    fail(limiter, "alice", "10.0.0.2", 4)
    assert not limiter.is_blocked("alice", "10.0.0.3")

    fail(limiter, "bob", "10.0.0.1", 2)
    assert limiter.is_blocked("carol", "10.0.0.1")