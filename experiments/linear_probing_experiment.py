"""Compare separate chaining and linear probing across load factors."""

import csv
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.hash_table import HashTable
from src.linear_probing import LinearProbingHashTable


BUCKET_COUNT = 4093
LOAD_FACTORS = tuple(step / 10 for step in range(1, 10))
UNSUCCESSFUL_TRIALS = 10_000
RANDOM_SEED = 6
OUTPUT_DIRECTORY = Path(__file__).resolve().parent


def _random_url(rng, namespace, index):
    suffix = rng.getrandbits(64)
    return f"https://{namespace}-{index}-{suffix:016x}.example/path"


def _chaining_probe_count(table, key, expected_present):
    index = table._index_for(key, len(table._buckets))
    node = table._buckets[index]
    probes = 0
    while node is not None:
        probes += 1
        if node.key == key:
            if not expected_present:
                raise AssertionError(f"unsuccessful probe unexpectedly found {key}")
            return probes
        node = node.next
    if expected_present:
        raise AssertionError(f"successful probe did not find {key}")
    return probes


def _linear_probe_count(table, key, expected_present):
    capacity = len(table._slots)
    index = table._index_for(key, capacity)
    probes = 0
    for _ in range(capacity):
        probes += 1
        entry = table._slots[index]
        if entry is None:
            if expected_present:
                raise AssertionError(f"successful probe did not find {key}")
            return probes
        if entry.key == key:
            if not expected_present:
                raise AssertionError(f"unsuccessful probe unexpectedly found {key}")
            return probes
        index = (index + 1) % capacity

    if expected_present:
        raise AssertionError(f"successful probe did not find {key}")
    raise AssertionError("unsuccessful probe did not encounter an empty slot")


def _averages(table, keys, misses, counter):
    successful = sum(counter(table, key, True) for key in keys) / len(keys)
    unsuccessful = sum(counter(table, key, False) for key in misses) / len(misses)
    return successful, unsuccessful


def _measure(load_factor, rng):
    item_count = round(load_factor * BUCKET_COUNT)
    urls = [_random_url(rng, "probe", index) for index in range(item_count)]
    misses = [
        _random_url(rng, "missing", index)
        for index in range(UNSUCCESSFUL_TRIALS)
    ]

    chaining = HashTable(BUCKET_COUNT, max_load=None)
    linear = LinearProbingHashTable(BUCKET_COUNT, max_load=None)
    for url in urls:
        chaining[url] = url
        linear[url] = url

    chain_success, chain_failure = _averages(
        chaining, urls, misses, _chaining_probe_count
    )
    linear_success, linear_failure = _averages(
        linear, urls, misses, _linear_probe_count
    )

    actual_load = item_count / BUCKET_COUNT
    return {
        "target_load_factor": load_factor,
        "load_factor": actual_load,
        "item_count": item_count,
        "chaining_success_measured": chain_success,
        "chaining_success_theory": 1 + actual_load / 2,
        "chaining_failure_measured": chain_failure,
        "chaining_failure_theory": actual_load,
        "linear_success_measured": linear_success,
        "linear_success_theory": 0.5 * (1 + 1 / (1 - actual_load)),
        "linear_failure_measured": linear_failure,
        "linear_failure_theory": 0.5 * (1 + 1 / (1 - actual_load) ** 2),
    }


def _write_csv(results):
    path = OUTPUT_DIRECTORY / "linear_probing_results.csv"
    fields = (
        "target_load_factor",
        "load_factor",
        "item_count",
        "chaining_success_measured",
        "chaining_success_theory",
        "chaining_failure_measured",
        "chaining_failure_theory",
        "linear_success_measured",
        "linear_success_theory",
        "linear_failure_measured",
        "linear_failure_theory",
    )
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for result in results:
            row = dict(result)
            for field in fields:
                if field not in ("item_count",):
                    row[field] = f"{result[field]:.6f}"
            writer.writerow(row)
    return path


def _write_svg(results):
    width, height = 1120, 700
    chart_width = 430
    chart_top, chart_bottom = 110, 560
    chart_height = chart_bottom - chart_top
    chart_lefts = (110, 610)
    panels = (
        (
            "Successful searches",
            "success",
            (
                "chaining_success_measured",
                "chaining_success_theory",
                "linear_success_measured",
                "linear_success_theory",
            ),
        ),
        (
            "Unsuccessful searches",
            "failure",
            (
                "chaining_failure_measured",
                "chaining_failure_theory",
                "linear_failure_measured",
                "linear_failure_theory",
            ),
        ),
    )
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">',
        "<style>text{font-family:Arial,sans-serif;fill:#222}"
        ".axis{stroke:#444;stroke-width:1}.grid{stroke:#ddd;stroke-width:1}"
        ".chain-measured{stroke:#1769aa;fill:none;stroke-width:2.5}"
        ".chain-theory{stroke:#1769aa;fill:none;stroke-width:2.5;"
        "stroke-dasharray:7 5}.linear-measured{stroke:#df6c00;fill:none;"
        "stroke-width:2.5}.linear-theory{stroke:#df6c00;fill:none;"
        "stroke-width:2.5;stroke-dasharray:7 5}</style>",
        '<rect width="100%" height="100%" fill="white"/>',
        '<text x="560" y="34" text-anchor="middle" font-size="21">'
        "Linear probing vs separate chaining (4093 buckets)</text>",
    ]

    for panel_index, (title, _, keys) in enumerate(panels):
        left = chart_lefts[panel_index]
        right = left + chart_width
        y_max = math.ceil(
            max(result[key] for result in results for key in keys) * 1.1
        )
        y_max = max(y_max, 1)
        svg.append(
            f'<text x="{(left + right) / 2}" y="78" text-anchor="middle" '
            f'font-size="17">{title}</text>'
        )
        for tick in range(6):
            value = y_max * tick / 5
            y = chart_bottom - chart_height * tick / 5
            svg.append(
                f'<line class="grid" x1="{left}" y1="{y:.1f}" '
                f'x2="{right}" y2="{y:.1f}"/>'
            )
            svg.append(
                f'<text x="{left - 12}" y="{y + 4:.1f}" text-anchor="end" '
                f'font-size="12">{value:.1f}</text>'
            )
        svg.extend(
            (
                f'<line class="axis" x1="{left}" y1="{chart_top}" '
                f'x2="{left}" y2="{chart_bottom}"/>',
                f'<line class="axis" x1="{left}" y1="{chart_bottom}" '
                f'x2="{right}" y2="{chart_bottom}"/>',
            )
        )
        for tick in range(6):
            load = tick / 5
            x = left + chart_width * load
            svg.append(
                f'<text x="{x:.1f}" y="{chart_bottom + 20}" '
                f'text-anchor="middle" font-size="12">{load:.1f}</text>'
            )
        svg.append(
            f'<text x="{(left + right) / 2}" y="{chart_bottom + 46}" '
            'text-anchor="middle" font-size="13">Load factor (items / buckets)</text>'
        )
        svg.append(
            f'<text transform="translate({left - 57} '
            f'{(chart_top + chart_bottom) / 2}) rotate(-90)" '
            'text-anchor="middle" font-size="13">Average probes</text>'
        )

        series = (
            (keys[0], "chain-measured"),
            (keys[1], "chain-theory"),
            (keys[2], "linear-measured"),
            (keys[3], "linear-theory"),
        )
        for key, series_class in series:
            points = []
            for result in results:
                x = left + chart_width * result["load_factor"]
                y = chart_bottom - chart_height * result[key] / y_max
                points.append(f"{x:.2f},{y:.2f}")
            svg.append(
                f'<polyline class="{series_class}" points="{" ".join(points)}"/>'
            )

    legend = (
        ("chain-measured", "Chaining measured"),
        ("chain-theory", "Chaining theory"),
        ("linear-measured", "Linear probing measured"),
        ("linear-theory", "Linear probing theory"),
    )
    legend_x = (70, 330, 590, 850)
    for (series_class, label), x in zip(legend, legend_x):
        svg.append(
            f'<line x1="{x}" y1="650" x2="{x + 35}" y2="650" '
            f'class="{series_class}"/>'
        )
        svg.append(f'<text x="{x + 42}" y="654" font-size="13">{label}</text>')
    svg.append("</svg>")

    path = OUTPUT_DIRECTORY / "linear_probing_results.svg"
    path.write_text("\n".join(svg) + "\n", encoding="utf-8")
    return path


def main():
    rng = random.Random(RANDOM_SEED)
    results = [_measure(load_factor, rng) for load_factor in LOAD_FACTORS]
    csv_path = _write_csv(results)
    svg_path = _write_svg(results)

    print(
        "alpha | chain success measured/theory | chain failure measured/theory "
        "| linear success measured/theory | linear failure measured/theory"
    )
    for result in results:
        print(
            f"{result['target_load_factor']:.1f} | "
            f"{result['chaining_success_measured']:.3f}/"
            f"{result['chaining_success_theory']:.3f} | "
            f"{result['chaining_failure_measured']:.3f}/"
            f"{result['chaining_failure_theory']:.3f} | "
            f"{result['linear_success_measured']:.3f}/"
            f"{result['linear_success_theory']:.3f} | "
            f"{result['linear_failure_measured']:.3f}/"
            f"{result['linear_failure_theory']:.3f}"
        )
    print(f"Saved {csv_path} and {svg_path}")


if __name__ == "__main__":
    main()
