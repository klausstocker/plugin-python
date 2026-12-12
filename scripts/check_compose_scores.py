"""Grade three reference answers against a running Programming and Jobe stack."""

import argparse
import json
from pathlib import Path
from urllib.request import Request, urlopen


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
SCORE_FIELDS = {
    "schuelerErgebnis", "zielEinheit", "punkteIst", "punkteSoll", "status", "htmlScoreInfo", "feedback",
}


def score_requests():
    for plugin_type, example, extension, grade in (
        ("Python", "Python/calculate_sum", "py", 3),
        ("Cpp", "CPP/calculate_sum", "cpp", 5),
        ("SQL", "SQL/select_products", "sql", 7),
    ):
        directory = EXAMPLES / example
        test_file = "test_answer.cpp" if plugin_type == "Cpp" else "test_answer.py"
        config = {
            "indication": (directory / f"template.{extension}").read_text(encoding="utf-8"),
            "validation": (directory / test_file).read_text(encoding="utf-8"),
            "cpuTime": 10,
            "datasetVariables": [],
            "evalConfig": {"runAtTest": True},
        }
        if plugin_type == "SQL":
            config.update(
                preparation=(directory / "preparation.sql").read_text(encoding="utf-8"),
                preparationLanguage="sql",
            )
        else:
            config.update(files={}, linterConfig="", formatterConfig="", linterWeight=0.0)
            config["evalConfig"]["lintAtTest"] = False
        if plugin_type == "Cpp":
            config.update(language="cpp", compilerFlags="")

        answer_file = "solution.sql" if plugin_type == "SQL" else f"answer.{extension}"
        yield {
            "typ": plugin_type,
            "name": f"compose-smoke-{plugin_type}",
            "antwort": (directory / answer_file).read_text(encoding="utf-8"),
            "config": json.dumps(config),
            "grade": grade,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base_url", help="Base URL for the Programming service")
    args = parser.parse_args()
    score_url = f"{args.base_url.rstrip('/')}/open/score"

    for payload in score_requests():
        request = Request(
            score_url, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"},
        )
        plugin_type = payload["typ"]
        grade = payload["grade"]
        with urlopen(request, timeout=60) as response:
            result = json.load(response)
            if response.status != 200 or result.keys() != SCORE_FIELDS:
                raise SystemExit(f"{plugin_type}: unexpected score response: {response.status} {result}")
        if (result["status"], result["punkteIst"], result["punkteSoll"]) != ("OK", grade, grade):
            raise SystemExit(f"{plugin_type}: expected {grade}/{grade} with status OK, got {result}")
        print(f"{plugin_type}: {grade}/{grade}", flush=True)


if __name__ == "__main__":
    main()
