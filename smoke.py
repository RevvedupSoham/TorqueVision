"""Check inference plumbing with a user-supplied car image."""
import sys
from pathlib import Path

from app import compare, HTTPException

photo = Path(sys.argv[1]).read_bytes()
single = compare(photo, "")
pair = compare(photo, "0.4,0.4,0.55,0.55")
assert len(single) == 1 and len(pair) == 2
assert all(len(result["top"]) == 3 for result in single + pair)
assert single[0]["top"][0][0] == pair[0]["top"][0][0]
for raw, mask in [(photo, "0,0,2,2"), (b"invalid", "")]:
    try:
        compare(raw, mask)
    except HTTPException as error:
        assert error.status_code == 400
    else:
        raise AssertionError("Invalid input accepted")
print("Passed. Original and masked predictions", pair)
