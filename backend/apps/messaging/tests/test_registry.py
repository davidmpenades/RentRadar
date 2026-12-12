from apps.messaging.realtime.registry import ConnectionRegistry


def registry(**limits):
    return ConnectionRegistry(**limits)


def test_the_connections_up_to_the_limits_are_admitted():
    connections = registry()

    for number in range(5):
        admission = connections.admit(1, "10.0.0.1", f"c{number}")
        assert admission.accepted is True
        assert admission.evict == []


def test_the_sixth_connection_of_an_account_evicts_the_oldest():
    connections = registry()
    for number in range(5):
        connections.admit(1, "10.0.0.1", f"c{number}")

    admission = connections.admit(1, "10.0.0.1", "c5")

    assert admission.accepted is True
    assert admission.evict == ["c0"]


def test_an_evicted_connection_stops_counting_at_once():
    connections = registry()
    for number in range(6):
        connections.admit(1, "10.0.0.1", f"c{number}")

    # c0 ya no cuenta: la siguiente expulsa a c1 y no a c0 otra vez
    assert connections.admit(1, "10.0.0.1", "c6").evict == ["c1"]


def test_the_limit_of_one_account_does_not_touch_another():
    connections = registry()
    for number in range(5):
        connections.admit(1, "10.0.0.1", f"c{number}")

    admission = connections.admit(2, "10.0.0.1", "other")

    assert admission.accepted is True
    assert admission.evict == []


def test_the_connection_21_of_an_address_is_refused():
    connections = registry()
    for number in range(20):
        assert connections.admit(number, "10.0.0.1", f"c{number}").accepted is True

    admission = connections.admit(99, "10.0.0.1", "late")

    assert admission.accepted is False
    assert admission.evict == []


def test_another_address_has_its_own_limit():
    connections = registry(per_address=1)
    connections.admit(1, "10.0.0.1", "first")

    assert connections.admit(2, "10.0.0.2", "second").accepted is True


def test_a_refused_connection_evicts_nobody_and_is_not_registered():
    connections = registry(per_user=1, per_address=1)
    connections.admit(1, "10.0.0.1", "first")

    refused = connections.admit(1, "10.0.0.1", "second")

    assert refused.accepted is False
    assert refused.evict == []
    # Al liberar la primera, la dirección queda libre: la segunda no ocupaba sitio
    connections.release("first")
    assert connections.admit(1, "10.0.0.1", "third").evict == []


def test_releasing_a_connection_frees_its_account_and_its_address():
    connections = registry(per_user=1, per_address=1)
    connections.admit(1, "10.0.0.1", "first")

    connections.release("first")

    admission = connections.admit(1, "10.0.0.1", "second")
    assert admission.accepted is True
    assert admission.evict == []


def test_releasing_an_unknown_connection_changes_nothing():
    connections = registry(per_user=1)
    connections.admit(1, "10.0.0.1", "first")

    connections.release("unknown")
    connections.release("unknown")

    assert connections.admit(1, "10.0.0.1", "second").evict == ["first"]
