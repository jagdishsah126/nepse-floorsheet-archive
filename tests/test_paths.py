from nepse_archive.paths import (
    DOCS_DIR,
    FLOORSHEET_DIR,
    REPORTS_DIR,
    REPO_ROOT,
    SUMMARY_DIR,
)


def test_paths_are_resolved_from_the_package_location():
    assert (REPO_ROOT / "README.md").is_file()
    assert (REPO_ROOT / "pyproject.toml").is_file()
    assert FLOORSHEET_DIR == REPO_ROOT / "Floorsheet"
    assert SUMMARY_DIR == REPO_ROOT / "Summary"
    assert REPORTS_DIR == REPO_ROOT / "Reports"
    assert DOCS_DIR == REPO_ROOT / "docs"


def test_public_data_paths_keep_their_stable_names():
    # External raw URLs depend on these exact directory names.
    assert FLOORSHEET_DIR.name == "Floorsheet"
    assert SUMMARY_DIR.name == "Summary"
