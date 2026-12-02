import csv
import io
from typing import Iterable, Sequence
from fastapi.responses import StreamingResponse


def rows_to_csv_response(
    filename: str,
    headers: Sequence[str],
    rows: Iterable[Sequence],
) -> StreamingResponse:
    """Stream tabular rows as a downloadable CSV attachment."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(headers)
    for row in rows:
        writer.writerow(["" if val is None else val for val in row])

    buffer.seek(0)
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
