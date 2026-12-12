from importlib.metadata import version


def test_redis_client_stays_below_eight():
    # Con redis 8 la espera de channels-redis vence a los 5 s y corta el canal
    assert int(version("redis").split(".")[0]) < 8
