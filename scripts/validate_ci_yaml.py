import sys
import yaml

path = ".github/workflows/ci.yml"
try:
    with open(path, encoding="utf-8") as f:
        yaml.safe_load(f)
    print("YAML_OK")
except Exception as e:
    print("YAML_ERROR:", type(e).__name__)
    print(str(e))
    sys.exit(1)
