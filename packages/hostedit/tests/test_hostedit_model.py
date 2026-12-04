import pytest

from hostedit_cli.model import HostEntry, HostsDocument


def test_parse_and_serialize_preserve_unmodified_lines_and_endings() -> None:
    source = (
        b"# hosts header\r\n"
        b"\r\n"
        b"127.0.0.1\tlocalhost local # keep this comment\r\n"
        b"unrecognized content stays untouched\r\n"
        b"::1 ipv6-localhost"
    )

    document = HostsDocument.from_bytes(source)

    assert document.to_bytes() == source
    rows = document.entry_rows()
    assert [index for index, _ in rows] == [2, 4]
    assert rows[0][1] == HostEntry(
        "127.0.0.1",
        ("localhost", "local"),
        " # keep this comment",
    )
    assert rows[1][1].address == "::1"


def test_search_and_duplicate_names_are_case_insensitive() -> None:
    document = HostsDocument.from_text(
        "192.0.2.1 alpha alias # first\n2001:db8::1 ALPHA other # second\n# alpha in comment only\n"
    )

    assert document.search("ALPHA") == [0, 1, 2]
    assert document.duplicate_names() == {"alpha": (0, 1)}
    assert document.duplicate_names_for_line(0) == ("alpha",)
    assert document.duplicate_names_for_line(1) == ("ALPHA",)


def test_duplicate_name_within_one_entry_is_reported() -> None:
    document = HostsDocument.from_text("192.0.2.1 same SAME\n")

    assert document.duplicate_names() == {"same": (0,)}
    assert document.duplicate_names_for_line(0) == ("same", "SAME")


def test_add_edit_and_remove_preserve_other_lines_and_comments() -> None:
    source = "# heading\nraw unrecognized line\n192.0.2.1 old alias  # keep\n"
    document = HostsDocument.from_text(source)

    document.edit_entry(2, HostEntry("2001:db8::1", ("new", "alias"), "  # keep"))
    added_index = document.add_entry(HostEntry("198.51.100.7", ("added",)))
    document.remove_entry(added_index)

    assert document.to_text() == (
        "# heading\nraw unrecognized line\n2001:db8::1 new alias  # keep\n"
    )


def test_adding_to_file_without_final_newline_keeps_that_convention() -> None:
    document = HostsDocument.from_text("192.0.2.1 first")

    document.add_entry(HostEntry("192.0.2.2", ("second",)))

    assert document.to_text() == "192.0.2.1 first\n192.0.2.2 second"


@pytest.mark.parametrize(
    ("address", "names"),
    [
        ("not-an-ip", ("example",)),
        ("192.0.2.1%eth0", ("example",)),
        ("192.0.2.1", ()),
        ("192.0.2.1", ("two words",)),
        ("192.0.2.1", ("name#comment",)),
    ],
)
def test_invalid_entries_are_rejected(address: str, names: tuple[str, ...]) -> None:
    with pytest.raises(ValueError):
        HostEntry(address, names)


def test_duplicate_hosts_file_lines_remain_editable_as_separate_rows() -> None:
    document = HostsDocument.from_text("192.0.2.1 duplicate\n192.0.2.2 duplicate\n")

    document.edit_entry(1, HostEntry("192.0.2.2", ("renamed",)))

    assert document.to_text() == "192.0.2.1 duplicate\n192.0.2.2 renamed\n"
