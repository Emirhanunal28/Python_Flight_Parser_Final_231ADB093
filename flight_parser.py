#!/usr/bin/env python3
"""
Flight Schedule Parser and Query Tool
"""

import argparse
import csv
import json
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional

# -----------------------------
# STUDENT INFO (EDIT IF NEEDED)
# -----------------------------
STUDENT_ID = "231ADB093"
STUDENT_NAME = "Emirhan"
STUDENT_LASTNAME = "Unal"

# -----------------------------
# CONSTANTS
# -----------------------------
DATETIME_FORMAT = "%Y-%m-%d %H:%M"


@dataclass
class ErrorRecord:
    file_path: Path
    line_number: int
    line_text: str
    message: str


def parse_datetime(value: str, field_name: str, errors: List[str]) -> Optional[datetime]:
    try:
        return datetime.strptime(value, DATETIME_FORMAT)
    except ValueError:
        errors.append(f"invalid {field_name} datetime")
        return None


def validate_row(fields: List[str]) -> Tuple[Optional[Dict[str, Any]], List[str]]:
    """
    Validate one CSV row (already split into fields).
    Returns:
        (flight_dict or None, list_of_error_messages)
    """
    errors: List[str] = []

    if len(fields) < 6:
        errors.append("missing required fields")
        return None, errors
    elif len(fields) > 6:
        errors.append("too many fields")
        return None, errors

    flight_id, origin, destination, dep_str, arr_str, price_str = [f.strip() for f in fields]

    # flight_id: 2–8 alphanumeric characters
    if not flight_id:
        errors.append("missing flight_id field")
    else:
        if not (2 <= len(flight_id) <= 8):
            if len(flight_id) < 2:
                errors.append("flight_id too short (less than 2 characters)")
            else:
                errors.append("flight_id too long (more than 8 characters)")
        if not flight_id.isalnum():
            errors.append("flight_id must be alphanumeric")

    # origin and destination: 3 uppercase letters
    if not origin:
        errors.append("missing origin field")
    else:
        if not (len(origin) == 3 and origin.isalpha() and origin.isupper()):
            errors.append("invalid origin code")

    if not destination:
        errors.append("missing destination field")
    else:
        if not (len(destination) == 3 and destination.isalpha() and destination.isupper()):
            errors.append("invalid destination code")

    # datetimes
    dep_dt = parse_datetime(dep_str, "departure", errors) if dep_str else None
    arr_dt = parse_datetime(arr_str, "arrival", errors) if arr_str else None

    if dep_dt and arr_dt:
        if arr_dt <= dep_dt:
            errors.append("arrival before departure")

    # price: positive float
    price: Optional[float] = None
    if not price_str:
        errors.append("missing price field")
    else:
        try:
            price = float(price_str)
            if price < 0:
                errors.append("negative price value")
            elif price == 0:
                errors.append("price must be positive")
        except ValueError:
            errors.append("invalid price value")

    if errors:
        return None, errors

    flight = {
        "flight_id": flight_id,
        "origin": origin,
        "destination": destination,
        "departure_datetime": dep_str,
        "arrival_datetime": arr_str,
        "price": price,
    }
    return flight, []


def parse_csv_file(path: Path) -> Tuple[List[Dict[str, Any]], List[ErrorRecord]]:
    """
    Parse a single CSV file and return valid flights + error records.
    """
    flights: List[Dict[str, Any]] = []
    errors: List[ErrorRecord] = []

    try:
        with path.open("r", encoding="utf-8") as f:
            for line_number, raw_line in enumerate(f, start=1):
                line = raw_line.rstrip("\n")

                # Skip completely empty lines (no error record, as per spec)
                if not line.strip():
                    continue

                # Comment lines (starting with '#')
                if line.lstrip().startswith("#"):
                    errors.append(
                        ErrorRecord(
                            file_path=path,
                            line_number=line_number,
                            line_text=line,
                            message="comment line, ignored for data parsing",
                        )
                    )
                    continue

                # Use csv.reader on a single line for correct splitting
                try:
                    row = next(csv.reader([line]))
                except Exception:
                    errors.append(
                        ErrorRecord(
                            file_path=path,
                            line_number=line_number,
                            line_text=line,
                            message="failed to parse CSV line",
                        )
                    )
                    continue

                # Header row detection: flight_id,origin,...
                if row and row[0].strip().lower() == "flight_id":
                    # quietly skip header
                    continue

                flight, row_errors = validate_row(row)
                if row_errors:
                    errors.append(
                        ErrorRecord(
                            file_path=path,
                            line_number=line_number,
                            line_text=line,
                            message=", ".join(row_errors),
                        )
                    )
                else:
                    if flight is not None:
                        flights.append(flight)
    except FileNotFoundError:
        print(f"ERROR: File not found: {path}", file=sys.stderr)
    except OSError as e:
        print(f"ERROR: Could not read file {path}: {e}", file=sys.stderr)

    return flights, errors


def parse_directory(dir_path: Path) -> Tuple[List[Dict[str, Any]], List[ErrorRecord]]:
    """
    Parse all .csv files in a directory.
    """
    all_flights: List[Dict[str, Any]] = []
    all_errors: List[ErrorRecord] = []

    if not dir_path.is_dir():
        print(f"ERROR: Not a directory: {dir_path}", file=sys.stderr)
        return all_flights, all_errors

    csv_files = sorted(dir_path.glob("*.csv"))
    if not csv_files:
        print(f"WARNING: No .csv files found in {dir_path}", file=sys.stderr)

    for csv_file in csv_files:
        flights, errors = parse_csv_file(csv_file)
        all_flights.extend(flights)
        all_errors.extend(errors)

    return all_flights, all_errors


def write_db_json(flights: List[Dict[str, Any]], output_path: Path) -> None:
    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with output_path.open("w", encoding="utf-8") as f:
            json.dump(flights, f, indent=2)
        print(f"Saved valid flights to {output_path}")
    except OSError as e:
        print(f"ERROR: Could not write JSON file {output_path}: {e}", file=sys.stderr)


def write_errors_txt(errors: List[ErrorRecord], output_dir: Path) -> None:
    if not errors:
        print("No invalid lines or comments, errors.txt not created.")
        return

    errors_path = output_dir / "errors.txt"
    try:
        with errors_path.open("w", encoding="utf-8") as f:
            for e in errors:
                # Only show file name, not full path, to keep it cleaner
                file_name = e.file_path.name
                f.write(
                    f"Line {e.line_number} ({file_name}): {e.line_text} -> {e.message}\n"
                )
        print(f"Saved error report to {errors_path}")
    except OSError as e:
        print(f"ERROR: Could not write errors.txt: {e}", file=sys.stderr)


def load_db_from_json(path: Path) -> List[Dict[str, Any]]:
    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, list):
            print(f"ERROR: JSON DB must be an array of flights: {path}", file=sys.stderr)
            return []
        print(f"Loaded {len(data)} flights from {path}")
        return data
    except FileNotFoundError:
        print(f"ERROR: JSON DB file not found: {path}", file=sys.stderr)
        return []
    except json.JSONDecodeError as e:
        print(f"ERROR: Failed to parse JSON DB {path}: {e}", file=sys.stderr)
        return []


def load_queries(path: Path) -> List[Dict[str, Any]]:
    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        print(f"ERROR: Query file not found: {path}", file=sys.stderr)
        return []
    except json.JSONDecodeError as e:
        print(f"ERROR: Failed to parse query JSON {path}: {e}", file=sys.stderr)
        return []

    if isinstance(data, dict):
        return [data]
    elif isinstance(data, list):
        # filter only dicts
        return [q for q in data if isinstance(q, dict)]
    else:
        print("ERROR: Query JSON must be an object or an array of objects.", file=sys.stderr)
        return []


def filter_flights(flights: List[Dict[str, Any]], query: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Apply one query object on the flights list.
    """
    def matches(f: Dict[str, Any]) -> bool:
        # Exact matches for strings
        if "flight_id" in query:
            if f.get("flight_id") != query["flight_id"]:
                return False
        if "origin" in query:
            if f.get("origin") != query["origin"]:
                return False
        if "destination" in query:
            if f.get("destination") != query["destination"]:
                return False

        # datetime filters
        try:
            f_dep = datetime.strptime(f["departure_datetime"], DATETIME_FORMAT)
        except Exception:
            return False
        try:
            f_arr = datetime.strptime(f["arrival_datetime"], DATETIME_FORMAT)
        except Exception:
            return False

        if "departure_datetime" in query:
            try:
                q_dep = datetime.strptime(query["departure_datetime"], DATETIME_FORMAT)
            except ValueError:
                # invalid query datetime => no matches
                return False
            if f_dep < q_dep:
                return False

        if "arrival_datetime" in query:
            try:
                q_arr = datetime.strptime(query["arrival_datetime"], DATETIME_FORMAT)
            except ValueError:
                return False
            if f_arr > q_arr:
                return False

        # price filter (<=)
        if "price" in query:
            try:
                q_price = float(query["price"])
            except (TypeError, ValueError):
                return False
            if float(f.get("price", 0.0)) > q_price:
                return False

        return True

    return [f for f in flights if matches(f)]


def write_query_response(
    queries: List[Dict[str, Any]],
    flights: List[Dict[str, Any]],
    output_dir: Path,
) -> None:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M")
    filename = (
        f"response_{STUDENT_ID}_{STUDENT_NAME}_{STUDENT_LASTNAME}_{timestamp}.json"
    )
    response_path = output_dir / filename

    response_data: List[Dict[str, Any]] = []
    for q in queries:
        matches = filter_flights(flights, q)
        response_data.append(
            {
                "query": q,
                "matches": matches,
            }
        )

    try:
        output_dir.mkdir(parents=True, exist_ok=True)
        with response_path.open("w", encoding="utf-8") as f:
            json.dump(response_data, f, indent=2)
        print(f"Saved query results to {response_path}")
    except OSError as e:
        print(f"ERROR: Could not write query response file: {e}", file=sys.stderr)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Flight schedule CSV parser and query tool."
    )

    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "-i",
        "--input",
        metavar="CSV_FILE",
        help="Parse a single CSV file",
    )
    group.add_argument(
        "-d",
        "--dir",
        metavar="FOLDER",
        help="Parse all .csv files in a folder",
    )
    group.add_argument(
        "-j",
        "--jsondb",
        metavar="DB_JSON",
        help="Load existing JSON database instead of parsing CSVs",
    )

    parser.add_argument(
        "-o",
        "--output",
        metavar="OUTPUT_JSON",
        help="Optional custom output path for valid flights JSON (default: ./db.json)",
    )
    parser.add_argument(
        "-q",
        "--query",
        metavar="QUERY_JSON",
        help="Execute queries from JSON file on loaded database",
    )

    return parser


def main(argv: List[str]) -> None:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    flights: List[Dict[str, Any]] = []
    errors: List[ErrorRecord] = []

    # Determine output JSON path
    if args.output:
        output_json_path = Path(args.output)
    else:
        output_json_path = Path("db.json")

    # ---------------------------------
    # 1) Load data (CSV or JSON DB)
    # ---------------------------------
    if args.jsondb:
        # Load existing DB instead of parsing CSVs
        flights = load_db_from_json(Path(args.jsondb))
        # No errors.txt in this branch (no CSV parsing)
    else:
        # Parsing CSV(s) is required if no -j
        if args.input:
            csv_path = Path(args.input)
            flights, errors = parse_csv_file(csv_path)
        elif args.dir:
            dir_path = Path(args.dir)
            flights, errors = parse_directory(dir_path)
        else:
            parser.print_help()
            print("\nERROR: You must provide either -i, -d, or -j.", file=sys.stderr)
            return

        # Save valid flights to JSON
        write_db_json(flights, output_json_path)

        # Save errors.txt (in same folder as DB JSON)
        write_errors_txt(errors, output_json_path.parent)

    # ---------------------------------
    # 2) Run queries if requested
    # ---------------------------------
    if args.query:
        if not flights:
            print(
                "WARNING: No flights loaded; query results will be empty.",
                file=sys.stderr,
            )
        queries = load_queries(Path(args.query))
        if queries:
            # Put query responses in same folder as DB JSON by default
            response_dir = output_json_path.parent if not args.jsondb else Path(".")
            write_query_response(queries, flights, response_dir)


if __name__ == "__main__":
    main(sys.argv[1:])