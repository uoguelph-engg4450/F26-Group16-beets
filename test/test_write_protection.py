"""Tests for `write.exclude_fields` (#3720): KAN-55 and KAN-56."""

from __future__ import annotations

from mediafile import MediaFile

from beets.library.models import protected_fields
from beets.test.helper import IOMixin, TestHelper
from beets.util import syspath


class WriteProtectionBase(IOMixin, TestHelper):
    """An item whose file matches the library, then title and album are
    changed in the library only.
    """

    def changed_item(self):
        item = self.add_item_fixture()
        item.read()
        self.before = self.file_tags(item)
        item.title = "new title"
        item.album = "new album"
        item.store()
        return item

    @staticmethod
    def file_tags(item):
        mf = MediaFile(syspath(item.path))
        return mf.title, mf.album


class TestWriteProtection(WriteProtectionBase):
    def test_unknown_name_warns_and_is_ignored(self, caplog):
        item = self.changed_item()
        self.config["write"]["exclude_fields"] = ["bogus"]
        with caplog.at_level("WARNING", logger="beets"):
            self.run_command("write")
        assert "unknown field 'bogus'" in caplog.text
        assert self.file_tags(item) == ("new title", "new album")

    def test_empty_fields_writes_nothing(self):
        item = self.changed_item()
        item.write(fields=set())
        assert self.file_tags(item) == self.before


class TestProtectedFieldsBranches(TestHelper):
    """Branches of `protected_fields` not reached by the tests in
    test_library.py.
    """

    def test_section_without_exclude_fields(self):
        self.config.clear()
        self.config["write"] = {}
        assert protected_fields() == frozenset()

    def test_exclude_fields_is_none(self):
        self.config.clear()
        self.config["write"]["exclude_fields"] = None
        assert protected_fields() == frozenset()
