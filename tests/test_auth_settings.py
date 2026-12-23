import pytest


from app.auth.settings import USER_PROPOSALS, SettingsStore



def test_user_proposals_are_off_by_default(engine):
    settings = SettingsStore(engine)

    assert settings.user_proposals_enabled() is False
    assert settings.get(USER_PROPOSALS) is False


def test_setting_is_stored_and_survives_restart(engine):
    SettingsStore(engine).set(USER_PROPOSALS, True)

    assert SettingsStore(engine).user_proposals_enabled() is True


@pytest.mark.parametrize("action", ["get", "set"])
def test_unknown_key_is_rejected(engine, action):
    settings = SettingsStore(engine)
    arguments = ("unknown_key",) if action == "get" else ("unknown_key", True)

    with pytest.raises(ValueError):
        getattr(settings, action)(*arguments)


def test_value_of_wrong_type_is_rejected(engine):
    settings = SettingsStore(engine)

    with pytest.raises(ValueError):
        settings.set(USER_PROPOSALS, "yes")
    assert settings.user_proposals_enabled() is False