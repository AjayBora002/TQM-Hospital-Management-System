# Test Execution Evidence

- **Timestamp:** `2026-12-06T17:45:59`
- **Command:** `py -3.14 -m pytest tests/test_validators.py -v`
- **Exit Code:** `0`

## Output
```text
============================= test session starts =============================
platform win32 -- Python 3.14.5, pytest-9.2.0, pluggy-1.7.0 -- C:\Python314\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\boraa\Music\HMS_Project_AjayBora
plugins: anyio-4.15.1
collecting ... collected 6 items

tests/test_validators.py::TestValidators::test_billing_payload_validation PASSED [ 16%]
tests/test_validators.py::TestValidators::test_date_validation PASSED    [ 33%]
tests/test_validators.py::TestValidators::test_patient_payload_validation_failure PASSED [ 50%]
tests/test_validators.py::TestValidators::test_patient_payload_validation_success PASSED [ 66%]
tests/test_validators.py::TestValidators::test_phone_validation PASSED   [ 83%]
tests/test_validators.py::TestValidators::test_time_validation PASSED    [100%]

============================== 6 passed in 0.11s ==============================
```
