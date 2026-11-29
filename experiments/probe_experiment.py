"""Measure separate-chaining probe counts across hash-table load factors."""

import csv
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.hash_table import HashTable


BUCKET_COUNT = 4093
LOAD_FACTORS = tuple(step / 4 for step in range(1, 17))
UNSUCCESSFUL_TRIALS = 10_000
RANDOM_SEED = 6
OUTPUT_DIRECTORY = Path(__file__).resolve().parent


def _random_url(rng, namespace, index):
    suffix = rng.getrandbits(64)
    return f"https://{namespace}-{index}-{suffix:016x}.example/path"


def _probe_count(table, key, expected_present):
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


def _measure(load_factor, rng):
    item_count = round(load_factor * BUCKET_COUNT)
    urls = [
        _random_url(rng, "probe", index)
        for index in range(item_count)
    ]
    table = HashTable(BUCKET_COUNT, max_load=None)
    for url in urls:
        table[url] = url

    successful_probes = sum(
        _probe_count(table, url, expected_present=True) for url in urls
    )
    unsuccessful_probes = sum(
        _probe_count(
            table,
            _random_url(rng, "missing", index),
            expected_present=False,
        )
        for index in range(UNSUCCESSFUL_TRIALS)
    )
    actual_load = item_count / BUCKET_COUNT
    return {
        "target_load_factor": load_factor,
        "load_factor": actual_load,
        "item_count": item_count,
        "successful_measured": successful_probes / item_count,
        "successful_theory": 1 + actual_load / 2,
        "unsuccessful_measured": unsuccessful_probes / UNSUCCESSFUL_TRIALS,
        "unsuccessful_theory": actual_load,
    }


def _write_csv(results):
    path = OUTPUT_DIRECTORY / "results.csv"
    fieldnames = (
        "target_load_factor",
        "load_factor",
        "item_count",
        "successful_measured",
        "successful_theory",
        "unsuccessful_measured",
        "unsuccessful_theory",
    )
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(
            {
                **result,
                "target_load_factor": f"{result['target_load_factor']:.2f}",
                "load_factor": f"{result['load_factor']:.6f}",
                "successful_measured": f"{result['successful_measured']:.6f}",
                "successful_theory": f"{result['successful_theory']:.6f}",
                "unsuccessful_measured": f"{result['unsuccessful_measured']:.6f}",
                "unsuccessful_theory": f"{result['unsuccessful_theory']:.6f}",
            }
            for result in results
        )
    return path


def _write_svg(results):
    width, height = 960, 520
    chart_width, chart_height = 390, 350
    chart_top, chart_bottom = 85, 435
    chart_lefts = (85, 525)
    y_max = 5
    colors = {"measured": "#1769aa", "theory": "#d1495b"}
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">',
        "<style>text{font-family:Arial,sans-serif;fill:#222}"
        ".axis{stroke:#444;stroke-width:1}.grid{stroke:#ddd;stroke-width:1}"
        ".measured{stroke:#1769aa;fill:none;stroke-width:2.5}"
        ".theory{stroke:#d1495b;fill:none;stroke-width:2.5;"
        "stroke-dasharray:7 5}</style>",
        '<rect width="100%" height="100%" fill="white"/>',
        '<text x="480" y="32" text-anchor="middle" font-size="21">'
        "Separate-chaining probe counts (4093 buckets)</text>",
    ]

    for chart_index, (title, measured_key, theory_key) in enumerate(
        (
            ("Successful searches", "successful_measured", "successful_theory"),
            (
                "Unsuccessful searches",
                "unsuccessful_measured",
                "unsuccessful_theory",
            ),
        )
    ):
        left = chart_lefts[chart_index]
        right = left + chart_width
        svg.append(
            f'<text x="{(left + right) / 2}" y="66" text-anchor="middle" '
            f'font-size="17">{title}</text>'
        )
        for tick in range(6):
            y = chart_bottom - tick * chart_height / y_max
            svg.append(
                f'<line class="grid" x1="{left}" y1="{y:.1f}" '
                f'x2="{right}" y2="{y:.1f}"/>'
            )
            svg.append(
                f'<text x="{left - 12}" y="{y + 4:.1f}" text-anchor="end" '
                f'font-size="12">{tick}</text>'
            )
        svg.extend(
            (
                f'<line class="axis" x1="{left}" y1="{chart_top}" '
                f'x2="{left}" y2="{chart_bottom}"/>',
                f'<line class="axis" x1="{left}" y1="{chart_bottom}" '
                f'x2="{right}" y2="{chart_bottom}"/>',
            )
        )
        for tick in range(5):
            x = left + tick * chart_width / 4
            svg.append(
                f'<text x="{x:.1f}" y="{chart_bottom + 20}" '
                f'text-anchor="middle" font-size="12">{tick}</text>'
            )
        svg.append(
            f'<text x="{(left + right) / 2}" y="{chart_bottom + 46}" '
            'text-anchor="middle" font-size="13">Load factor (items / buckets)</text>'
        )
        svg.append(
            f'<text transform="translate({left - 55} '
            f'{(chart_top + chart_bottom) / 2}) rotate(-90)" '
            'text-anchor="middle" font-size="13">Average nodes compared</text>'
        )

        for series_key, series_class in (
            (measured_key, "measured"),
            (theory_key, "theory"),
        ):
            points = []
            for result in results:
                x = left + result["load_factor"] * chart_width / 4
                y = chart_bottom - result[series_key] * chart_height / y_max
                points.append(f"{x:.2f},{y:.2f}")
            svg.append(
                f'<polyline class="{series_class}" points="{" ".join(points)}"/>'
            )

    svg.extend(
        (
            '<line x1="333" y1="477" x2="365" y2="477" class="measured"/>',
            '<text x="372" y="481" font-size="13">Measured</text>',
            '<line x1="485" y1="477" x2="517" y2="477" class="theory"/>',
            '<text x="524" y="481" font-size="13">Theory</text>',
            "</svg>",
        )
    )
    path = OUTPUT_DIRECTORY / "results.svg"
    path.write_text("\n".join(svg) + "\n", encoding="utf-8")
    return path


def main():
    rng = random.Random(RANDOM_SEED)
    results = [_measure(load_factor, rng) for load_factor in LOAD_FACTORS]
    csv_path = _write_csv(results)
    svg_path = _write_svg(results)

    print(
        "target α | actual α | success measured/theory | "
        "failure measured/theory"
    )
    for result in results:
        print(
            f"{result['target_load_factor']:8.2f} | "
            f"{result['load_factor']:8.4f} | "
            f"{result['successful_measured']:.4f}/"
            f"{result['successful_theory']:.4f} | "
            f"{result['unsuccessful_measured']:.4f}/"
            f"{result['unsuccessful_theory']:.4f}"
        )
    print(f"Saved {csv_path} and {svg_path}")


if __name__ == "__main__":
    main()
