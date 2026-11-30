import os

import pytest

from pathedit.model import PathModel, entry_status, validate_new_entry, validate_serialized_path


def test_unset_and_empty_path_are_distinct():
    unset = PathModel.from_environment({})
    empty = PathModel.from_environment({"PATH": ""})
    assert unset.was_set is False and unset.entries == []
    assert empty.was_set is True and [e.value for e in empty.entries] == [""]


def test_round_trip_and_ordered_mutations():
    model = PathModel(["/first", "/second"])
    model.add("/third", 1)
    model.edit(1, "/edited")
    model.move(2, 0)
    assert model.serialize() == os.pathsep.join(["/second", "/first", "/edited"])
    model.remove(1)
    assert model.serialize() == os.pathsep.join(["/second", "/edited"])


def test_dedupe_exact_values_preserves_first_occurrence():
    model = PathModel(["/bin", "/usr/bin", "/bin", "/usr//bin"])
    assert model.deduplicate() == 1
    assert [e.value for e in model.entries] == ["/bin", "/usr/bin", "/usr//bin"]


def test_remove_value_removes_all_exact_matches():
    model = PathModel(["/bin", "/x", "/bin"])
    assert model.remove_value("/bin") == 2
    assert model.serialize() == "/x"


@pytest.mark.parametrize("value", ["a" + os.pathsep + "b", "a\nb", "a\rb", "a\x00b", "a\x1bb"])
def test_rejects_invalid_new_entry(value):
    with pytest.raises(ValueError):
        validate_new_entry(value)


def test_rejects_newline_in_serialized_path():
    with pytest.raises(ValueError):
        validate_serialized_path("/bin:/with\nnewline")


def test_status_labels(tmp_path):
    directory = tmp_path / "tools with spaces"
    directory.mkdir()
    seen = set()
    assert entry_status(str(directory), seen) == "OK"
    assert entry_status(str(directory), seen) == "DUPLICATE"
    assert entry_status(str(tmp_path / "absent"), set()) == "MISSING"
    assert entry_status("relative", set()) == "RELATIVE"
    assert entry_status("", set()) == "EMPTY"
    managed = tmp_path / ".local" / "share" / "mise" / "shims"
    managed.mkdir(parents=True)
    assert entry_status(str(managed), set()) == "DYNAMIC?"


def test_missing_indices_preserve_relative_entries_that_exist(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "here").mkdir()
    model = PathModel(["here", "missing"])
    assert model.missing_indices() == [1]


def test_dynamic_path_heuristic_reports_runtime_manager_entries():
    from pathedit.cli import _dynamic_entries

    result = _dynamic_entries("/usr/bin:/home/u/.local/share/mise/shims:/repo/.venv/bin")
    assert result == ["/home/u/.local/share/mise/shims", "/repo/.venv/bin"]


def test_directory_completion_preserves_spaces_and_slashes(tmp_path):
    from pathedit.tui import _complete_directory

    (tmp_path / "tools with spaces").mkdir()
    completed = _complete_directory(str(tmp_path / "tools with"))
    assert completed == str(tmp_path / "tools with spaces") + os.sep
