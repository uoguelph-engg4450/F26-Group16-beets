"""Tests for `beet write -F/--field -e/--exclude-field` (KAN-49, KAN-50)."""

import pytest
from mediafile import MediaFile

from beets.exceptions import UserError
from beets.library import Item
from beets.test.helper import TestHelper
from beets.ui.commands.write import resolve_write_fields


def all_tag_fields() -> frozenset[str]:
    """The tag fields at call time, including plugin fields."""
    return frozenset(set(MediaFile.fields()) & Item._media_fields)


class TestResolveWriteFields(TestHelper):
    def test_no_options_selects_all_tag_fields(self):
        assert resolve_write_fields(None, None) == all_tag_fields()

    def test_no_options_removes_protected(self):
        self.config["write"]["exclude_fields"] = ["genres"]
        assert resolve_write_fields(None, None) == all_tag_fields() - {"genres"}

    def test_selection(self):
        assert resolve_write_fields(["title", "artist"], None) == {
            "title",
            "artist",
        }

    def test_selection_overrides_protection(self):
        self.config["write"]["exclude_fields"] = ["genres"]
        assert resolve_write_fields(["genres"], None) == {"genres"}

    def test_exclude_without_selection(self):
        assert resolve_write_fields(None, ["title"]) == all_tag_fields() - {
            "title"
        }

    def test_exclude_wins_over_selection(self):
        assert resolve_write_fields(["title", "artist"], ["title"]) == {
            "artist"
        }

    def test_nothing_left_is_error(self):
        with pytest.raises(UserError, match="no fields left"):
            resolve_write_fields(["title"], ["title"])

    def test_unknown_selected_field(self):
        with pytest.raises(UserError, match="unknown field 'titel'"):
            resolve_write_fields(["titel"], None)

    def test_unknown_excluded_field(self):
        with pytest.raises(UserError, match="unknown field 'titel'"):
            resolve_write_fields(None, ["titel"])

    def test_selected_non_tag_field_warns_then_errors(self, caplog):
        with caplog.at_level("WARNING", logger="beets"):
            with pytest.raises(UserError, match="no fields left"):
                resolve_write_fields(["length"], None)
        assert "field 'length' is not stored in music files" in caplog.text

    def test_excluded_non_tag_field_only_warns(self, caplog):
        with caplog.at_level("WARNING", logger="beets"):
            assert resolve_write_fields(["title"], ["length"]) == {"title"}
        assert "field 'length' is not stored in music files" in caplog.text

    def test_plugin_field_is_accepted(self, monkeypatch):
        names = [*MediaFile.fields(), "customtag"]
        monkeypatch.setattr(
            MediaFile, "fields", classmethod(lambda cls: iter(names))
        )
        monkeypatch.setattr(
            Item, "_media_fields", Item._media_fields | {"customtag"}
        )
        assert resolve_write_fields(["customtag"], None) == {"customtag"}


class TestWriteCommandFields(TestHelper):
    def _synced_item(self):
        """Item whose file matches the library, then change the library."""
        item = self.add_item_fixture(
            title="old title", artist="old artist", year=2001
        )
        item.write()
        item.title = "new title"
        item.artist = "new artist"
        item.year = 2020
        item.store()
        return item

    def test_field_writes_only_that_field(self):
        item = self._synced_item()
        self.run_command("write", "-F", "title")
        mf = MediaFile(item.filepath)
        assert mf.title == "new title"
        assert mf.artist == "old artist"
        assert mf.year == 2001

    def test_exclude_field_skips_that_field(self):
        item = self._synced_item()
        self.run_command("write", "-e", "artist")
        mf = MediaFile(item.filepath)
        assert mf.title == "new title"
        assert mf.year == 2020
        assert mf.artist == "old artist"

    def test_no_options_writes_everything(self):
        item = self._synced_item()
        self.run_command("write")
        mf = MediaFile(item.filepath)
        assert (mf.title, mf.artist, mf.year) == (
            "new title",
            "new artist",
            2020,
        )

    def test_protected_field_not_written_by_default(self):
        self.config["write"]["exclude_fields"] = ["year"]
        item = self._synced_item()
        self.run_command("write")
        mf = MediaFile(item.filepath)
        assert mf.title == "new title"
        assert mf.year == 2001

    def test_field_overrides_protection(self):
        self.config["write"]["exclude_fields"] = ["year"]
        item = self._synced_item()
        self.run_command("write", "-F", "year")
        mf = MediaFile(item.filepath)
        assert mf.year == 2020
        assert mf.title == "old title"

    def test_preview_lists_what_a_write_would_write(self, capsys):
        item = self._synced_item()
        capsys.readouterr()  # Discard output from setup.
        self.run_command("write", "-p", "-F", "title")
        output = capsys.readouterr().out
        assert "new title" in output
        assert "new artist" not in output
        # Preview must not touch the file.
        assert MediaFile(item.filepath).title == "old title"
        # A real write then changes exactly what the preview showed.
        self.run_command("write", "-F", "title")
        mf = MediaFile(item.filepath)
        assert mf.title == "new title"
        assert mf.artist == "old artist"

    def test_unknown_field_fails_and_writes_nothing(self):
        item = self._synced_item()
        with pytest.raises(UserError, match="unknown field 'titel'"):
            self.run_command("write", "-F", "titel")
        assert MediaFile(item.filepath).title == "old title"

    def test_no_fields_left_fails_and_writes_nothing(self):
        item = self._synced_item()
        with pytest.raises(UserError, match="no fields left"):
            self.run_command("write", "-F", "title", "-e", "title")
        assert MediaFile(item.filepath).title == "old title"

    def test_no_matching_items_is_error(self):
        with pytest.raises(UserError, match="No matching items"):
            self.run_command("write", "-F", "title")

    def test_missing_file_is_skipped(self, caplog):
        item = self._synced_item()
        item.filepath.unlink()
        with caplog.at_level("INFO", logger="beets"):
            self.run_command("write", "-F", "title")
        assert "missing file" in caplog.text

    def test_unreadable_file_is_skipped(self, caplog):
        item = self._synced_item()
        item.filepath.write_bytes(b"this is not an audio file")
        with caplog.at_level("INFO", logger="beets"):
            self.run_command("write", "-F", "title")
        assert "error reading" in caplog.text

    def test_unknown_exclude_field_fails_and_writes_nothing(self):
        item = self._synced_item()
        with pytest.raises(UserError, match="unknown field 'titel'"):
            self.run_command("write", "-e", "titel")
        assert MediaFile(item.filepath).title == "old title"

    def test_plain_write_passes_no_fields(self, monkeypatch):
        item = self._synced_item()
        calls = []
        original = Item.try_sync

        def spy(self_, write, move, with_album=True, **kwargs):
            calls.append(kwargs)
            return original(self_, write, move, with_album, **kwargs)

        monkeypatch.setattr(Item, "try_sync", spy)
        self.run_command("write")
        assert calls == [{}]
        assert MediaFile(item.filepath).title == "new title"
