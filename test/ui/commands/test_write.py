import mediafile
import pytest

from beets import library
from beets.exceptions import UserError
from beets.plugins import BeetsPlugin
from beets.test.helper import BeetsTestCase, IOMixin, TestHelper
from beets.util import syspath


class WriteTest(IOMixin, BeetsTestCase):
    def write_cmd(self, *args):
        return self.run_with_output("write", *args)

    def test_update_mtime(self):
        item = self.add_item_fixture()
        item["title"] = "a new title"
        item.store()

        item = self.lib.items().get()
        assert item.mtime == 0

        self.write_cmd()
        item = self.lib.items().get()
        assert item.mtime == item.current_mtime()

    def test_non_metadata_field_unchanged(self):
        """Changing a non-"tag" field like `bitrate` and writing should
        have no effect.
        """
        # An item that starts out "clean".
        item = self.add_item_fixture()
        item.read()

        # ... but with a mismatched bitrate.
        item.bitrate = 123
        item.store()

        output = self.write_cmd()

        assert output == ""

    def test_write_metadata_field(self):
        item = self.add_item_fixture()
        item.read()
        old_title = item.title

        item.title = "new title"
        item.store()

        output = self.write_cmd()

        assert f"{old_title} -> new title" in output


class TestWriteFieldOptions(IOMixin, TestHelper):
    """`beet write -F/--field` and `-e/--exclude-field` (#3720).

    Every test starts from an item whose file matches the library, then
    changes title, artist and album in the library only, so each test can
    see exactly which of those three reached the file.
    """

    NO_MATCH = "title:no-song-has-this-title"

    @pytest.fixture
    def customtag(self):
        """Register a media field the way a plugin does, then remove it."""
        BeetsPlugin().add_media_field(
            "customtag",
            mediafile.MediaField(
                mediafile.MP3DescStorageStyle("customtag"),
                mediafile.StorageStyle("customtag"),
            ),
        )
        yield
        delattr(mediafile.MediaFile, "customtag")
        library.Item._media_fields.remove("customtag")

    def changed_item(self, fmt: str = "MP3") -> library.Item:
        item = self.add_item_fixture(format=fmt)
        item.read()
        self.before = self.file_tags(item)
        item.title = "new title"
        item.artist = "new artist"
        item.album = "new album"
        item.store()
        return item

    @staticmethod
    def file_tags(item: library.Item) -> tuple[str, str, str]:
        mf = mediafile.MediaFile(syspath(item.path))
        return mf.title, mf.artist, mf.album

    def write(self, *args: str) -> str:
        return self.run_with_output("write", *args)

    # --- R0: no options behaves as before ------------------------------------
    def test_no_options_writes_every_changed_field(self):
        item = self.changed_item()
        self.write()
        assert self.file_tags(item) == ("new title", "new artist", "new album")

    def changed_customtag_item(self) -> library.Item:
        item = self.changed_item()
        item["customtag"] = "F#"
        item.store()
        return item

    def test_plugin_media_field_still_written_without_options(self, customtag):
        """Fields added by plugins are not in `Item._media_tag_fields`, so
        plain `beet write` must not restrict the write to that set (Q1).
        """
        item = self.changed_customtag_item()
        self.write()
        assert mediafile.MediaFile(syspath(item.path)).customtag == "F#"

    def test_plugin_media_field_can_be_selected(self, customtag):
        item = self.changed_customtag_item()
        self.write("-F", "customtag")
        assert mediafile.MediaFile(syspath(item.path)).customtag == "F#"
        assert self.file_tags(item) == self.before

    # --- R1: -F writes only the named fields ----------------------------------
    @pytest.mark.parametrize("opt", ["-F", "--field"])
    def test_field_writes_only_that_field(self, opt):
        item = self.changed_item()
        self.write(opt, "title")
        _, artist, album = self.before
        assert self.file_tags(item) == ("new title", artist, album)

    def test_field_can_be_repeated(self):
        item = self.changed_item()
        self.write("-F", "title", "-F", "artist")
        assert self.file_tags(item) == (
            "new title",
            "new artist",
            self.before[2],
        )

    def test_library_keeps_values_that_were_not_written(self):
        item = self.changed_item()
        self.write("-F", "title")
        assert self.lib.get_item(item.id).artist == "new artist"

    # --- R2: -e writes everything except the named fields ---------------------
    @pytest.mark.parametrize("opt", ["-e", "--exclude-field"])
    def test_exclude_field_writes_everything_else(self, opt):
        item = self.changed_item()
        self.write(opt, "artist")
        assert self.file_tags(item) == (
            "new title",
            self.before[1],
            "new album",
        )

    def test_exclude_field_is_removed_from_field_list(self):
        item = self.changed_item()
        self.write("-F", "title", "-F", "artist", "-e", "artist")
        _, artist, album = self.before
        assert self.file_tags(item) == ("new title", artist, album)

    # --- R5: the preview lists exactly what a real write writes ---------------
    def test_pretend_lists_only_selected_fields_and_writes_nothing(self):
        item = self.changed_item()
        out = self.write("-p", "-F", "title")
        assert "new title" in out
        assert "new artist" not in out
        assert self.file_tags(item) == self.before

    def test_pretend_output_matches_real_write(self):
        self.changed_item()
        preview = self.write("-p", "-e", "artist")
        real = self.write("-e", "artist")
        assert preview == real

    # --- R6: unknown names and empty selections are errors --------------------
    @pytest.mark.parametrize(
        "args",
        [("-F", "titel"), ("-e", "titel"), ("-F", "title", "-F", "titel")],
    )
    def test_unknown_field_is_an_error_and_nothing_is_written(self, args):
        item = self.changed_item()
        with pytest.raises(UserError, match="titel"):
            self.write(*args)
        assert self.file_tags(item) == self.before

    def test_unknown_field_is_reported_before_searching(self):
        self.changed_item()
        with pytest.raises(UserError, match="titel"):
            self.write("-F", "titel", self.NO_MATCH)

    def test_no_matching_items_is_still_reported(self):
        self.changed_item()
        with pytest.raises(UserError, match="No matching items to write"):
            self.write("-F", "title", self.NO_MATCH)

    @pytest.mark.parametrize(
        "args", [("-F", "length"), ("-F", "title", "-e", "title")]
    )
    def test_no_fields_left_is_an_error(self, args):
        item = self.changed_item()
        with pytest.raises(UserError, match="no fields"):
            self.write(*args)
        assert self.file_tags(item) == self.before

    # --- R7: names that are real fields but not tags warn and are dropped -----
    @pytest.mark.parametrize("name", ["length", "added"])
    def test_non_tag_field_warns_and_is_dropped(self, name, caplog):
        item = self.changed_item()
        with caplog.at_level("WARNING", logger="beets"):
            self.write("-F", "title", "-F", name)
        assert f"field '{name}' is not stored in music files" in caplog.text
        assert self.file_tags(item)[0] == "new title"

    # --- protected fields on the command line (UC5, UC8) ----------------------
    def test_protected_field_not_listed_without_options(self):
        self.config["write"]["exclude_fields"] = ["album"]
        self.changed_item()
        out = self.write("-p")
        assert "new title" in out
        assert "new album" not in out

    @pytest.mark.parametrize(
        "args, artist_written", [((), True), (("-e", "artist"), False)]
    )
    def test_protected_field_not_written(self, args, artist_written):
        self.config["write"]["exclude_fields"] = ["album"]
        item = self.changed_item()
        self.write(*args)
        artist = "new artist" if artist_written else self.before[1]
        assert self.file_tags(item) == ("new title", artist, self.before[2])

    def test_protected_field_named_with_field_is_written(self):
        self.config["write"]["exclude_fields"] = ["album"]
        item = self.changed_item()
        self.write("-F", "album")
        assert self.file_tags(item)[2] == "new album"

    # --- fields that share one stored tag (A3 risk table) ---------------------
    @pytest.mark.parametrize("fmt", ["MP3", "FLAC"])
    def test_year_alone_keeps_month_and_day(self, fmt):
        item = self.add_item_fixture(format=fmt)
        item.year, item.month, item.day = 2001, 5, 6
        item.store()
        self.write()
        item.year, item.month = 2002, 7
        item.store()
        self.write("-F", "year")
        mf = mediafile.MediaFile(syspath(item.path))
        assert (mf.year, mf.month, mf.day) == (2002, 5, 6)

    @pytest.mark.parametrize("fmt", ["MP3", "FLAC"])
    def test_track_alone_keeps_tracktotal(self, fmt):
        item = self.add_item_fixture(format=fmt)
        item.track, item.tracktotal = 1, 10
        item.store()
        self.write()
        item.track, item.tracktotal = 2, 12
        item.store()
        self.write("-F", "track")
        mf = mediafile.MediaFile(syspath(item.path))
        assert (mf.track, mf.tracktotal) == (2, 10)
