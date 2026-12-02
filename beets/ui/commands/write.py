"""The `write` command: write tag information to files."""

from __future__ import annotations

import os
from typing import TYPE_CHECKING, Protocol

from mediafile import MediaFile

from beets import library, logging, ui
from beets.exceptions import UserError
from beets.library.models import filter_protected, protected_fields
from beets.util import syspath

if TYPE_CHECKING:
    from collections.abc import Sequence

    from beets.library import Library


# Global logger.
log = logging.getLogger("beets")


class WriteCLIOpts(Protocol):
    force: bool
    pretend: bool
    field: list[str] | None
    exclude_field: list[str] | None


def _tag_fields() -> set[str]:
    """Return the item fields that are stored as tags in music files.

    Built at call time, so that fields added by plugins after import
    are included.
    """
    return set(MediaFile.fields()) & library.Item._media_fields


def _check_names(names: Sequence[str], option: str) -> list[str]:
    """Return the names in `names` that are stored in music files.

    An unknown name is an error. A field that is not stored in files
    (for example `length`) gets a warning and is dropped.
    """
    tags = _tag_fields()
    valid = []
    for name in names:
        if name not in library.Item._fields and name not in tags:
            raise UserError(f"{option}: unknown field '{name}'")
        if name not in tags:
            log.warning(
                "{}: field '{}' is not stored in music files, ignoring",
                option,
                name,
            )
            continue
        valid.append(name)
    return valid


def resolve_write_fields(
    selected: Sequence[str] | None, excluded: Sequence[str] | None
) -> frozenset[str]:
    """Return the names of the fields a write should write.

    `selected` is the -F list and `excluded` is the -e list. Without -F,
    every tag field except the protected ones is selected. With -F,
    exactly the named fields are selected, even protected ones. Names in
    `excluded` are then removed.

    Raises UserError for an unknown name or when no fields are left.
    """
    chosen_names = _check_names(selected or [], "-F/--field")
    excluded_names = _check_names(excluded or [], "-e/--exclude-field")

    if selected:  # Test the original list, not `chosen_names`.
        chosen = set(chosen_names)
    else:
        chosen = filter_protected(_tag_fields())

    chosen -= set(excluded_names)
    if not chosen:
        raise UserError("no fields left to write")
    return frozenset(chosen)


def write_items(
    lib: Library,
    query: Sequence[str],
    pretend: bool,
    force: bool,
    fields: frozenset[str] | None = None,
    write_fields: frozenset[str] | None = None,
) -> None:
    """Write tag information from the database to the respective files
    in the filesystem.

    `fields` is the set of tag fields shown in the preview; with `None`
    all tag fields are shown. `write_fields` restricts what is written;
    with `None` the files are written as before, so plugin media fields
    (for example mbpseudo) are still written.
    """
    items = lib.items(query)

    if not items:
        raise UserError("No matching items to write.")

    shown = fields if fields is not None else library.Item._media_tag_fields

    for item in items:
        # Item deleted?
        if not os.path.exists(syspath(item.path)):
            log.info("missing file: {.filepath}", item)
            continue

        # Get an Item object reflecting the "clean" (on-disk) state.
        try:
            clean_item = library.Item.from_path(item.path)
        except library.ReadError as exc:
            log.error("error reading {.filepath}: {}", item, exc)
            continue

        # Check for and display changes.
        changed = ui.show_model_changes(item, clean_item, shown, force)
        if (changed or force) and not pretend:
            # We use `try_sync` here to keep the mtime up to date in the
            # database.
            if write_fields is None:
                item.try_sync(True, False)
            else:
                # Protection is applied here for now. Moving it into
                # Item.write (and passing allow_protected) waits on the
                # scope decision for KAN-54.
                item.try_sync(True, False, fields=write_fields)


def write_func(lib: Library, opts: WriteCLIOpts, args: list[str]) -> None:
    # Resolve first, so a bad field name fails before any file access.
    fields = resolve_write_fields(opts.field, opts.exclude_field)
    restricted = bool(opts.field or opts.exclude_field or protected_fields())
    write_items(
        lib,
        args,
        opts.pretend,
        opts.force,
        fields,
        fields if restricted else None,
    )


write_cmd = ui.Subcommand("write", help="write tag information to files")
write_cmd.parser.add_option(
    "-p",
    "--pretend",
    action="store_true",
    default=False,
    help="show all changes but do nothing",
)
write_cmd.parser.add_option(
    "-f",
    "--force",
    action="store_true",
    default=False,
    help="write tags even if the existing tags match the database",
)
write_cmd.parser.add_option(
    "-F",
    "--field",
    action="append",
    dest="field",
    metavar="FIELD",
    help="write only this field (repeatable)",
)
write_cmd.parser.add_option(
    "-e",
    "--exclude-field",
    action="append",
    dest="exclude_field",
    metavar="FIELD",
    help="do not write this field (repeatable)",
)
write_cmd.func = write_func
