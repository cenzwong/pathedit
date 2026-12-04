import os

import pytest

from envedit_cli.model import EnvironmentChange
from envedit_cli.protocol import MAGIC, decode_result, encode_result, write_result


def test_round_trip_preserves_empty_multiline_and_shell_metacharacters():
    changes = [
        EnvironmentChange("EMPTY", "", "" + " "),
        EnvironmentChange("MULTILINE", "old\nvalue", "  new\n'quoted' $HOME;*\\  "),
        EnvironmentChange("REMOVED", "set", None),
        EnvironmentChange("NEW_EMPTY", None, ""),
        EnvironmentChange("RAW_BYTES", None, "byte:\udcff"),
    ]

    assert decode_result(encode_result(changes)) == (changes, 0)


def test_cancelled_result_has_no_changes():
    assert decode_result(encode_result([], status=3)) == ([], 3)
    with pytest.raises(ValueError, match="cancelled"):
        encode_result([EnvironmentChange("A", None, "value")], status=3)


@pytest.mark.parametrize(
    "change",
    [
        EnvironmentChange("A", "same", "same"),
        EnvironmentChange("A", None, None),
    ],
)
def test_encoder_rejects_noop_changes(change):
    with pytest.raises(ValueError, match="change"):
        encode_result([change])


def test_encoder_rejects_duplicate_names():
    changes = [EnvironmentChange("A", None, "one"), EnvironmentChange("A", "one", "two")]
    with pytest.raises(ValueError, match="same variable"):
        encode_result(changes)


@pytest.mark.parametrize(
    "payload",
    [
        b"bad\0END\00\0\0\0\0",
        MAGIC + b"S\0A\00\0\0new",  # missing the final NUL and terminator
        MAGIC + b"END\0+0\0\0\0\0",
        MAGIC + b"S\0A\00\0old\0new\0END\00\0\0\0\0",
    ],
)
def test_decoder_rejects_incomplete_or_invalid_streams(payload):
    with pytest.raises(ValueError):
        decode_result(payload)


def test_decoder_rejects_duplicate_names():
    changes = [EnvironmentChange("A", None, "one"), EnvironmentChange("A", "one", "two")]
    payload = (
        MAGIC
        + b"".join(
            field + b"\0"
            for change in changes
            for field in (
                b"S",
                os.fsencode(change.name),
                b"0" if change.old_value is None else b"1",
                b"" if change.old_value is None else os.fsencode(change.old_value),
                os.fsencode(change.new_value or ""),
            )
        )
        + b"END\00\0\0\0\0"
    )
    with pytest.raises(ValueError, match="duplicate"):
        decode_result(payload)


def test_write_result_handles_a_pipe():
    read_fd, write_fd = os.pipe()
    try:
        changes = [EnvironmentChange("A", None, "one\ntwo")]
        write_result(write_fd, changes)
        os.close(write_fd)
        write_fd = -1
        assert decode_result(os.read(read_fd, 4096)) == (changes, 0)
    finally:
        os.close(read_fd)
        if write_fd >= 0:
            os.close(write_fd)
