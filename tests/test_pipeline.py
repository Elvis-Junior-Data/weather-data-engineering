
def test_pipeline_executes_successfully(pipeline_run):
    assert pipeline_run["stdout"] is not None


def test_pipeline_reports_success(pipeline_run):
    output = (
        pipeline_run["stdout"] + "\n" + pipeline_run["stderr"]
    ).upper()

    assert "SUCCESS" in output, (
        "Le rapport final du pipeline ne contient pas SUCCESS."
    )


def test_pipeline_reports_five_cities(pipeline_run):
    output = pipeline_run["stdout"]

    assert "5" in output, (
        "Le rapport du pipeline ne semble pas mentionner "
        "les cinq villes."
    )


def test_pipeline_reports_120_observations(pipeline_run):
    output = pipeline_run["stdout"]

    assert "120" in output, (
        "Le rapport du pipeline ne semble pas mentionner "
        "les 120 observations."
    )
