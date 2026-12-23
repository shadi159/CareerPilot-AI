from evaluation.benchmark_pdf import benchmark
from evaluation.run_dataset import summarize


def test_generated_benchmark():
    report=benchmark()
    assert report["case_count"]==6
    metrics=report["aggregate"]
    assert metrics["status_matches"]==1
    assert metrics["warning_matches"]==1
    assert metrics["reading_order_matches"]==1
    assert metrics["required_phrase_recall"]==1
    assert metrics["character_error_rate"]<=.05


def test_empty_report():
    assert summarize([])=={"case_count":0,"aggregate":{},"cases":[]}
