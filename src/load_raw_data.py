
import os
from datetime import datetime, date

import psycopg
from dotenv import load_dotenv
from openpyxl import load_workbook


# Load environment variables
load_dotenv()

DB_CONFIG = {
    "host": os.getenv("DB_HOST"),
    "port": os.getenv("DB_PORT"),
    "dbname": os.getenv("DB_NAME"),
    "user": os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD")
}

EXCEL_FILE = os.getenv("EXCEL_FILE")


# Source column mapping
REQUIRED_COLUMNS = {
    "invoice": "invoice",
    "stockcode": "stock_code",
    "description": "description",
    "quantity": "quantity",
    "invoicedate": "invoice_date",
    "price": "price",
    "customerid": "customer_id",
    "country": "country"
}


def normalize_header(value):
    return "".join(
        str(value).lower().split()
    )


def convert_value(value):

    if value is None:
        return None

    if isinstance(value, (datetime, date)):
        return value.isoformat()

    return str(value)


def main():

    if not EXCEL_FILE or not os.path.exists(EXCEL_FILE):
        raise FileNotFoundError(
            f"Excel file not found: {EXCEL_FILE}"
        )

    workbook = load_workbook(
        EXCEL_FILE,
        read_only=True,
        data_only=True
    )

    insert_query = """
        COPY raw.retail_transactions (
            invoice,
            stock_code,
            description,
            quantity,
            invoice_date,
            price,
            customer_id,
            country,
            source_sheet,
            source_row
        )
        FROM STDIN
    """

    total_rows = 0

    try:
        with psycopg.connect(**DB_CONFIG) as conn:

            with conn.cursor() as cur:

                # Use this only for a fresh full reload.
                cur.execute(
                    "TRUNCATE TABLE raw.retail_transactions "
                    "RESTART IDENTITY"
                )

                with cur.copy(insert_query) as copy:

                    for sheet in workbook.worksheets:

                        print(
                            f"Processing worksheet: {sheet.title}"
                        )

                        rows = sheet.iter_rows(
                            values_only=True
                        )

                        headers = next(rows, None)

                        if headers is None:
                            continue

                        header_positions = {
                            normalize_header(name): index
                            for index, name in enumerate(headers)
                            if name is not None
                        }

                        missing = (
                            set(REQUIRED_COLUMNS)
                            - set(header_positions)
                        )

                        if missing:
                            raise ValueError(
                                f"Missing columns in "
                                f"{sheet.title}: {missing}"
                            )

                        sheet_count = 0

                        for source_row, row in enumerate(
                            rows, start=2
                        ):

                            # Ignore completely empty rows
                            if not any(
                                value is not None
                                for value in row
                            ):
                                continue

                            record = []

                            for source_name in REQUIRED_COLUMNS:

                                index = header_positions[source_name]

                                value = (
                                    row[index]
                                    if index < len(row)
                                    else None
                                )

                                record.append(
                                    convert_value(value)
                                )

                            record.extend([
                                sheet.title,
                                source_row
                            ])

                            copy.write_row(tuple(record))

                            sheet_count += 1

                        total_rows += sheet_count

                        print(
                            f"Rows processed: {sheet_count:,}"
                        )

            # The transaction commits when the connection
            # context exits successfully.

        print("\nDATA INGESTION COMPLETED")
        print(f"Total rows loaded: {total_rows:,}")

    finally:
        workbook.close()


if __name__ == "__main__":
    main()
