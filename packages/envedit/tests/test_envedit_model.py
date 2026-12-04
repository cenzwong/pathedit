import pytest

from envedit_cli.model import EnvironmentModel, display_value, is_secret_name, validate_name


def test_snapshot_distinguishes_empty_values_and_filters_integration_names():
    model = EnvironmentModel(
        {
            "PLAIN": "value",
            "EMPTY": "",
            "API_TOKEN": "hidden",
            "ENVEDIT_RC_FILE": "/tmp/private.rc",
            "__ENVEDIT_INTERNAL_OP": "internal",
            "BAD-NAME": "ignored",
        }
    )

    assert model.names == ["API_TOKEN", "EMPTY", "PLAIN"]
    assert model.get("EMPTY") == ""
    assert model.get("MISSING") is None
    assert display_value("EMPTY", "") == "<empty>"
    assert display_value("API_TOKEN", "hidden") == "<redacted>"
    assert display_value("API_TOKEN", "hidden", reveal=True) == "'hidden'"


def test_secret_name_heuristic_covers_common_credentials():
    assert is_secret_name("API_KEY")
    assert is_secret_name("service_password")
    assert is_secret_name("AUTHORIZATION")
    assert is_secret_name("DATABASE_URL")
    assert not is_secret_name("MONKEY_PATCH")


def test_set_unset_and_history_preserve_empty_and_multiline_values():
    model = EnvironmentModel({"EMPTY": "", "ORIGINAL": "before"})
    model.set("EMPTY", "after")
    model.set("NEW_VALUE", "  first line\n'quoted' $HOME;*  ")
    assert model.unset("ORIGINAL")
    assert not model.unset("MISSING")

    assert [(change.name, change.old_value, change.new_value) for change in model.changes()] == [
        ("EMPTY", "", "after"),
        ("NEW_VALUE", None, "  first line\n'quoted' $HOME;*  "),
        ("ORIGINAL", "before", None),
    ]
    assert model.undo()
    assert model.get("ORIGINAL") == "before"
    assert model.redo()
    assert model.get("ORIGINAL") is None


@pytest.mark.parametrize("name", ["", "1BAD", "bad-name", "bad.name", "a b", "A=B"])
def test_invalid_names_are_rejected(name):
    with pytest.raises(ValueError):
        validate_name(name)


@pytest.mark.parametrize(
    "name", ["ENVEDIT_SHELL_INTEGRATION", "ENVEDIT_RC_FILE", "__ENVEDIT_INTERNAL_I"]
)
def test_integration_names_are_reserved(name):
    with pytest.raises(ValueError, match="reserved"):
        validate_name(name)


def test_values_cannot_contain_nul():
    model = EnvironmentModel()
    with pytest.raises(ValueError, match="null"):
        model.set("SAFE", "not\0representable")
