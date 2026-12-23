"""Generic table source type: one row per concept, defined by configuration only.

Data is read through an injected fetch function. The identifier column is
only stripped, so codes stay exactly as in the source; names and
descriptions are whitespace-normalized. An unusable table raises
RuntimeError (reported as an unavailable source).
"""

import csv
import io
import logging
import zipfile
from dataclasses import dataclass

from openpyxl import load_workbook

from app.models.semantic import SemanticConcept
from app.sources.base import SemanticSource
from app.sources.generic.config_schema import TableSourceConfig
from app.sources.generic.rdf import Fetch
from app.sources.ranking import rank_scored


logger = logging.getLogger(__name__)

MAX_ROWS = 200_000
MAX_UNPACKED_BYTES = 100 * 1024 * 1024


@dataclass(frozen=True)
class TableData:
    """Rows of a table as text cells, and the sheet names (xlsx only)."""

    rows: list[list[str]]
    sheets: list[str]


@dataclass
class _Row:
    name: str
    description: str | None
    equivalents: list[str]


class GenericTableSource(SemanticSource):

    def __init__(self, config: TableSourceConfig, fetch: Fetch):
        self.config = config
        self._fetch = fetch
        self._rows: dict[str, _Row] | None = None

    # ---------- SemanticSource ----------

    def can_resolve(self, semantic_id: str) -> bool:
        return semantic_id.startswith(self.config.prefix)

    def resolve(self, semantic_id: str) -> SemanticConcept:
        if not self.can_resolve(semantic_id):
            raise ValueError(f"Unknown semantic ID: {semantic_id}")

        row = self._get_rows().get(semantic_id[len(self.config.prefix):])
        if row is None:
            raise ValueError(f"Unknown semantic ID: {semantic_id}")

        return SemanticConcept(
            semantic_id=semantic_id,
            source=self.config.id,
            name=row.name,
            description=row.description,
            properties=[],
            provenance={"source": self.config.id, "source_reference": semantic_id},
            equivalents=sorted(set(row.equivalents)),
        )

    def suggest(self, query: str) -> list[str]:
        return [semantic_id for _, semantic_id in self.suggest_ranked(query)]

    def suggest_ranked(self, query: str) -> list[tuple[int, str]]:
        if not query.strip():
            return []

        candidates = {
            self.config.prefix + key: [row.name, key]
            for key, row in self._get_rows().items()
        }
        return rank_scored(query, candidates)

    def load(self) -> int:
        """Load the table now (if not loaded yet); return the number of rows with an identifier."""
        return len(self._get_rows())

    def semantic_ids(self) -> list[str]:
        """Semantic IDs of all rows with an identifier, sorted; loads the table if needed."""
        return sorted(self.config.prefix + key for key in self._get_rows())

    def equivalents(self) -> dict[str, set[str]]:
        """Entries of the equivalence column per semantic ID."""
        return {
            self.config.prefix + key: set(row.equivalents)
            for key, row in self._get_rows().items()
            if row.equivalents
        }

    def names(self) -> dict[str, list[str]]:
        """Name of each row per semantic ID, for comparing concepts across sources.

        Loads the table if needed.
        """
        return {self.config.prefix + key: [row.name] for key, row in self._get_rows().items()}

    def find(self, reference: str) -> str | None:
        """Semantic ID of the row a semantic ID refers to, else None.

        The comparison is exact, like ``resolve``. A table has no namespace,
        so full IRIs are never found. Loads the table if needed.
        """
        if not self.can_resolve(reference):
            return None
        if reference[len(self.config.prefix):] not in self._get_rows():
            return None
        return reference

    # ---------- Loading ----------

    def _get_rows(self) -> dict[str, _Row]:
        if self._rows is None:
            raw = self._fetch(self.config.location, self.config.format)
            config = self.config
            table = read_table(
                raw, config.format, config.location, config.sheet, config.delimiter
            ).rows
            # Assigned only after a successful load, so errors are not cached.
            self._rows = self._index(table)
        return self._rows


    def _index(self, table: list[list[str]]) -> dict[str, _Row]:
        header_row = self.config.header_row
        if header_row > len(table):
            raise RuntimeError(
                f"Header row {header_row} is outside the table ({len(table)} rows): "
                f"{self.config.location}"
            )
        header = [cell.strip() for cell in table[header_row - 1]]

        def index_of(column: str | None) -> int | None:
            if column is None:
                return None
            if column not in header:
                raise RuntimeError(
                    f"Column '{column}' not found in header row {header_row}: "
                    f"{self.config.location}"
                )
            return header.index(column)

        columns = self.config.columns
        i_id = index_of(columns.id)
        i_name = index_of(columns.name)
        i_description = index_of(columns.description)
        i_equivalence = index_of(columns.equivalence)

        def cell(values: list[str], index: int | None) -> str:
            return values[index] if index is not None and index < len(values) else ""

        rows: dict[str, _Row] = {}
        first_row: dict[str, int] = {}
        for number, values in enumerate(table[header_row:], start=header_row + 1):
            key = cell(values, i_id).strip()
            if not key:
                continue  # empty rows, footnotes
            if key in rows:
                logger.warning(
                    "Skipped duplicate identifier '%s' in row %d of %s (row %d applies)",
                    key, number, self.config.location, first_row[key],
                )
                continue
            first_row[key] = number
            rows[key] = _Row(
                name=_normalize(cell(values, i_name)) or key,
                description=_normalize(cell(values, i_description)) or None,
                equivalents=cell(values, i_equivalence).replace(";", " ").split(),
            )

        if not rows:
            raise RuntimeError(f"Table has no rows with an identifier: {self.config.location}")
        return rows

def read_table(
    raw: bytes,
    fmt: str,
    location: str,
    sheet: str | None = None,
    delimiter: str | None = None,
) -> TableData:
    """Read a csv or xlsx table as text cells.

    ``sheet`` applies to xlsx only (default: first sheet), ``delimiter`` to
    csv only (default: detected). An unusable table raises RuntimeError.
    """
    if fmt == "csv":
        return TableData(_read_csv(raw, location, delimiter), [])
    return _read_xlsx(raw, location, sheet)


def _read_csv(raw: bytes, location: str, delimiter: str | None) -> list[list[str]]:
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise RuntimeError(f"Table is not valid UTF-8: {location}") from exc
    delimiter = delimiter or _guess_delimiter(text)
    rows = []
    for values in csv.reader(io.StringIO(text), delimiter=delimiter):
        rows.append(values)
        if len(rows) > MAX_ROWS:
            raise RuntimeError(f"Table has more than {MAX_ROWS} rows: {location}")
    return rows


def _read_xlsx(raw: bytes, location: str, sheet: str | None) -> TableData:
    # An xlsx file is a ZIP archive: check the declared unpacked size first.
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            unpacked = sum(info.file_size for info in archive.infolist())
    except zipfile.BadZipFile as exc:
        raise RuntimeError(f"Table is not a valid xlsx file: {location}") from exc
    if unpacked > MAX_UNPACKED_BYTES:
        raise RuntimeError(
            f"Table is larger than {MAX_UNPACKED_BYTES} bytes when unpacked: {location}"
        )

    try:
        workbook = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    except Exception as exc:
        raise RuntimeError(f"Table is not a valid xlsx file: {location}") from exc

    try:
        if sheet is None:
            worksheet = workbook.worksheets[0]
        elif sheet in workbook.sheetnames:
            worksheet = workbook[sheet]
        else:
            raise RuntimeError(
                f"Sheet '{sheet}' not found in {location} "
                f"(available: {', '.join(workbook.sheetnames)})"
            )
        rows = []
        for values in worksheet.iter_rows(values_only=True):
            rows.append([_cell_text(value) for value in values])
            if len(rows) > MAX_ROWS:
                raise RuntimeError(f"Table has more than {MAX_ROWS} rows: {location}")
        return TableData(rows, list(workbook.sheetnames))
    finally:
        workbook.close()


def _normalize(text: str) -> str:
    return " ".join(text.split())


def _guess_delimiter(text: str) -> str:
    """Delimiter that occurs equally often in most lines (robust against notes above the header)."""
    lines = [line for line in text.splitlines()[:200] if line.strip()]
    best, best_score = ",", (0, 0)
    for delimiter in (",", ";", "\t", "|"):
        counts = [line.count(delimiter) for line in lines if line.count(delimiter)]
        if not counts:
            continue
        mode = max(set(counts), key=counts.count)
        score = (counts.count(mode), mode)
        if score > best_score:
            best, best_score = delimiter, score
    return best

def _cell_text(value) -> str:
    """Cell value as text; whole numbers without ".0" (Excel stores numbers as floats)."""
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)