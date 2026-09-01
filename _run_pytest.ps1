Set-Location 'C:\Users\Admin\Desktop\final\QECTOR TEST PRE POST\qector-proof-suite-public-clean'
python -m pytest tests -q -m "not gpu" *> pytest_run_out.txt
$code = $LASTEXITCODE
Add-Content pytest_run_out.txt ("EXITCODE=" + $code)
