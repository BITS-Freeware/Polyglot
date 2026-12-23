"""Load string files as tables, and save translations into them.

A table is one set of keys in every language. A catalog is a table of its
own. Files of the other formats have one language each, which their path
says, and make a table together::

    fr.lproj/Localizable.strings
    fr.json, messages.fr.json, fr/messages.json
    fr=any/path.json                (on the command line)
"""

from __future__ import annotations

import os
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from polyglot import flat_json, locales, strings, stringsdict, xcstrings
from polyglot.errors import InputError
from polyglot.lint import model
from polyglot.lint.model import Normalized

Document = (
    xcstrings.Xcstrings
    | strings.StringsFile
    | stringsdict.StringsDict
    | flat_json.FlatJson
)
_READERS: dict[str, Callable[[bytes], Document]] = {
    ".xcstrings": xcstrings.parse,
    ".strings": strings.parse,
    ".stringsdict": stringsdict.parse,
    ".json": flat_json.parse,
}
# The folder of the development language's files in an Xcode project.
_BASE = "Base"


@dataclass
class StringFile:
    """One file, its document, and how its path names the language."""

    path: Path
    document: Document
    # The language, or "" for a catalog.
    locale: str = ""
    # The path with "{}" where the language is, or None if it has none.
    pattern: str | None = None


@dataclass
class Table:
    """One set of keys in every language."""

    normalized: Normalized
    # locale -> its file; a catalog has only "".
    files: dict[str, StringFile]
    changed: dict[Path, Document] = field(default_factory=dict)

    @property
    def catalog(self) -> xcstrings.Xcstrings | None:
        """The table's catalog, if it is one."""
        document = self.files[""].document if "" in self.files else None
        return document if isinstance(document, xcstrings.Xcstrings) else None

    def path_for(self, locale: str) -> str:
        """The file that has a locale's strings, or that lacks them."""
        file = self.files.get(locale) or self.files.get("")
        return str((file or self.files[self.normalized.source_locale]).path)

    def add_locale(self, wanted: str) -> str:
        """Make room for a locale; return the spelling that the table uses.

        A file that is already at the locale's path joins the table.
        """
        locales.check(wanted)
        known = locales.match(wanted, self.normalized.locales())
        locale = known or wanted
        self.normalized.values.setdefault(locale, {})
        if self.catalog is None and locale not in self.files:
            file = self.files[locale] = self._file_for(locale)
            self._merge(_normalize(file))
        return locale

    def _merge(self, other: Normalized) -> None:
        n = self.normalized
        n.values.update(other.values)
        n.variables.update(other.variables)
        n.duplicates += other.duplicates

    def _file_for(self, locale: str) -> StringFile:
        source = self.files[self.normalized.source_locale]
        if source.pattern is None:
            raise InputError(
                f"{source.path}: can't tell where to put {locale}; "
                "name the file by its locale, such as en.json or en/app.json"
            )
        path = Path(source.pattern.replace("{}", locale))
        if path.exists():
            file, _ = _read(str(path))
            file.locale = locale
            return file
        document: Document
        if isinstance(source.document, strings.StringsFile):
            document = strings.StringsFile()
        elif isinstance(source.document, stringsdict.StringsDict):
            document = stringsdict.StringsDict()
        else:
            assert isinstance(source.document, flat_json.FlatJson)
            document = flat_json.FlatJson(style=source.document.style)
        return StringFile(path, document, locale, source.pattern)

    def put(self, locale: str, key: str, variants: dict[str, str]) -> None:
        """Set translations by label, in the table and in the document."""
        n = self.normalized
        n.values[locale].setdefault(key, {}).update(variants)
        if variables := n.variables_for(locale, key, variants):
            n.variables.setdefault(locale, {})[key] = variables
        file = self.files.get(locale) or self.files[""]
        document = file.document
        if isinstance(document, xcstrings.Xcstrings):
            document.put(key, locale, variants)
        elif isinstance(document, stringsdict.StringsDict):
            like = self.files[n.source_locale].document
            assert isinstance(like, stringsdict.StringsDict)
            document.put(key, variants, like.get(key))
        elif isinstance(document, strings.StringsFile):
            document.set(key, variants[""], n.comments.get(key, ""))
        else:
            document.set(key, variants[""])
        self.changed[file.path] = document

    def save(self) -> list[Path]:
        """Write the files that changed; return their paths."""
        paths = list(self.changed)
        for path, document in self.changed.items():
            write_file(path, document.render())
        self.changed.clear()
        return paths


def write_file(path: Path, data: bytes) -> None:
    """Replace a file's content in one step, so that it's never half there."""
    path = path.resolve()  # keep a link, and write what it points to
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = path.stat().st_mode & 0o777 if path.exists() else None
    handle, name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(handle, "wb") as out:
            out.write(data)
        if mode is None:
            umask = os.umask(0)
            os.umask(umask)
            mode = 0o666 & ~umask
        os.chmod(name, mode)
        os.replace(name, path)
    except BaseException:
        os.unlink(name)
        raise


def load(paths: list[str], source: str | None = None) -> list[Table]:
    """Read files and group them into tables."""
    if source is not None:
        locales.check(source)
    tables: list[Table] = []
    groups: dict[str, list[StringFile]] = {}
    for name in paths:
        file, group = _read(name)
        if isinstance(file.document, xcstrings.Xcstrings):
            tables.append(_catalog_table(file, source))
        else:
            groups.setdefault(group, []).append(file)
    for files in groups.values():
        for part in _by_folder(files):
            tables.append(_files_table(part, source))
    return tables


def _read(name: str) -> tuple[StringFile, str]:
    prefix, _, rest = name.partition("=")
    explicit = prefix if rest and locales.is_known(prefix) else ""
    path = Path(rest if explicit and not Path(name).exists() else name)
    reader = _READERS.get(path.suffix.lower())
    if reader is None:
        kinds = ", ".join(_READERS)
        raise InputError(f"{path}: unknown kind of file (known: {kinds})")
    try:
        document = reader(path.read_bytes())
    except OSError as exc:
        raise InputError(f"{path}: {exc.strerror}") from exc
    except InputError as exc:
        raise InputError(f"{path}: {exc}") from exc
    if isinstance(document, xcstrings.Xcstrings):
        return StringFile(path, document), ""
    if explicit and str(path) != name:
        return StringFile(path, document, explicit), path.suffix.lower()
    locale, pattern = _locate(path)
    return StringFile(path, document, locale, pattern), _group(path, pattern)


def _locate(path: Path) -> tuple[str, str]:
    """The locale in a path, and the path with "{}" in its place."""
    folder = path.parent
    if folder.suffix.lower() == ".lproj":
        pattern = folder.with_name("{}" + folder.suffix) / path.name
        return folder.stem, str(pattern)
    if locales.is_known(path.stem):
        return path.stem, str(path.with_name("{}" + path.suffix))
    start, _, last = path.stem.rpartition(".")
    if start and locales.is_known(last):
        return last, str(path.with_name(f"{start}.{{}}{path.suffix}"))
    if locales.is_known(folder.name):
        return folder.name, str(folder.with_name("{}") / path.name)
    raise InputError(
        f"{path}: no locale in this path; name it like fr.lproj/{path.name}, "
        f"fr{path.suffix}, or fr/{path.name}, or give it as fr={path}"
    )


def _group(path: Path, pattern: str) -> str:
    """What the files of one table have in common, wherever they are."""
    name = Path(pattern).name
    return name if "{}" in name else f"{{}}/{path.name}"


def _by_folder(files: list[StringFile]) -> list[list[StringFile]]:
    """Split files that share a name but belong to different folders."""
    names = [locales.canonical(file.locale) for file in files]
    if len(set(names)) == len(names):
        return [files]
    folders: dict[str, dict[str, StringFile]] = {}
    for file, name in zip(files, names, strict=True):
        folder = folders.setdefault(file.pattern or "", {})
        if name in folder:
            both = f"{folder[name].path} and {file.path}"
            raise InputError(f"two files for {file.locale}: {both}")
        folder[name] = file
    return [list(folder.values()) for folder in folders.values()]


def _catalog_table(file: StringFile, source: str | None) -> Table:
    catalog = file.document
    assert isinstance(catalog, xcstrings.Xcstrings)
    if source is not None:
        used = {catalog.source_language(): None}
        for key in catalog:
            used.update(dict.fromkeys(catalog.entry(key).get("localizations", {})))
        found = locales.match(source, used)
        if found is None:
            raise InputError(f"{file.path}: no strings in the source language {source}")
        source = found
    return Table(model.from_xcstrings(catalog, source), {"": file})


def _files_table(files: list[StringFile], source: str | None) -> Table:
    wanted = source or "en"
    names = [file.locale for file in files]
    if _BASE in names and locales.match(wanted, names) is None:
        files[names.index(_BASE)].locale = wanted
        names = [file.locale for file in files]
    found = locales.match(wanted, names)
    if found is None:
        listed = ", ".join(str(file.path) for file in files)
        if source is not None or len(files) > 1:
            hint = "" if source else "; name the source with --source"
            raise InputError(
                f"no file for the source language {wanted}: {listed}{hint}"
            )
        found = names[0]
    parts = {file.locale: _normalize(file) for file in files}
    table = Table(parts.pop(found), {file.locale: file for file in files})
    for part in parts.values():
        table._merge(part)
    return table


def _normalize(file: StringFile) -> Normalized:
    if isinstance(file.document, strings.StringsFile):
        return model.from_strings(file.document, file.locale)
    if isinstance(file.document, stringsdict.StringsDict):
        return model.from_stringsdict(file.document, file.locale)
    assert isinstance(file.document, flat_json.FlatJson)
    return model.from_flat_json(file.document, file.locale)
