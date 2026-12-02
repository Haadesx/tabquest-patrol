from hypothesis import HealthCheck, settings

settings.register_profile(
    "patrol",
    max_examples=200,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
settings.load_profile("patrol")

from backend.tests.route_helpers import configured, data_dir, home  # noqa: E402,F401  (shared fixtures)
