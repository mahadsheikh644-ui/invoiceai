from streamlit.testing.v1 import AppTest


def test_page_starts_empty():
    at = AppTest.from_file("../app/ui.py", default_timeout=60).run()
    assert not at.exception
    assert "Upload some files" in at.info[0].value


def test_samples_show_data_checks_and_downloads():
    at = AppTest.from_file("../app/ui.py", default_timeout=60).run()
    at.button(key="samples").click().run()
    assert not at.exception
    assert len(at.expander) == 3
    assert [w.value for w in at.warning] == ["Subtotal plus tax is 21,500.00, but the total is 22,500.00."]
    assert len(at.success) == 2
    summary = at.dataframe[-1].value  # the editable tables come first
    assert list(summary["Vendor"]) == ["Karachi Office Supplies (Pvt) Ltd", "Lahore Print House", "Chai Corner Cafe"]
    assert "Sample results" in at.caption[0].value
